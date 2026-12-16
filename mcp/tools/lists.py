# -*- coding: utf-8 -*-
"""清单：行李清单与行前待办的归一化、生成、合并与增删勾选。

`lists.suggest` 只读 plan 里已有的天数/天气/行程/预订，不联网，可单测。
"""
import copy

import db
from ..registry import ToolError, register
from . import bookings as bookings_mod

PACKING_CATS = ("证件", "衣物", "电子", "洗护", "药品", "其他")
TODO_CATS = ("预订", "证件", "交通", "住宿", "行程", "其他")
CATS = {"packing": PACKING_CATS, "todo": TODO_CATS}
KINDS = ("packing", "todo")
MAX_ITEMS = 100
MAX_BAGS = 8
BAG_COLORS = ("#c9762b", "#2e6e8e", "#6b7f3a", "#8a5a9e", "#a8452f", "#c9a227")
AUTO_NOTE = "自动生成"


def _clean_text(value, limit=60):
    return str(value or "").strip()[:limit]


def _norm_qty(value):
    try:
        qty = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(99, qty))


def _kind_cat(kind, value):
    return value if value in CATS.get(kind, ()) else "其他"


def _assign_ids(items, prefix):
    used = {it["id"] for it in items if it.get("id")}
    n = 1
    for it in items:
        if it.get("id"):
            continue
        while "%s%d" % (prefix, n) in used:
            n += 1
        it["id"] = "%s%d" % (prefix, n)
        used.add(it["id"])


def normalize(plan):
    """就地补全 plan.lists（含 B11 箱包）；旧数据/脏数据都在这里收口。"""
    if not isinstance(plan, dict):
        plan = {}
    raw = plan.get("lists") if isinstance(plan.get("lists"), dict) else {}

    raw_bags = raw.get("bags") if isinstance(raw.get("bags"), list) else []
    bags, seen_bid, seen_bname = [], set(), set()
    for b in raw_bags:
        if not isinstance(b, dict) or len(bags) >= MAX_BAGS:
            continue
        name = _clean_text(b.get("name"), 20)
        if not name or name in seen_bname:
            continue
        bid = str(b.get("id") or "").strip()
        if not bid or bid in seen_bid:
            bid = ""
        try:
            limit_g = int(round(float(b.get("limit_g") or 0)))
        except (TypeError, ValueError):
            limit_g = 0
        if limit_g != 0 and not (500 <= limit_g <= 50000):
            limit_g = 0
        color = b.get("color") if b.get("color") in BAG_COLORS else BAG_COLORS[0]
        if bid:
            seen_bid.add(bid)
        seen_bname.add(name)
        bags.append({"id": bid, "name": name, "limit_g": limit_g, "color": color})
    _assign_ids(bags, "b")
    bag_ids = {b["id"] for b in bags}

    out = {"packing": [], "todo": [], "bags": bags}
    for kind, prefix in (("packing", "p"), ("todo", "t")):
        src = raw.get(kind) if isinstance(raw.get(kind), list) else []
        seen_text, seen_id, items = set(), set(), []
        for it in src:
            if not isinstance(it, dict):
                continue
            text = _clean_text(it.get("text"))
            if not text or text in seen_text:
                continue
            if len(items) >= MAX_ITEMS:
                break
            cid = str(it.get("id") or "").strip()
            if cid and cid in seen_id:
                cid = ""
            row = {
                "id": cid,
                "text": text,
                "cat": _kind_cat(kind, it.get("cat")),
                "qty": _norm_qty(it.get("qty")),
                "assignee": _clean_text(it.get("assignee"), 20),
                "done": bool(it.get("done")),
                "note": _clean_text(it.get("note"), 140),
                "auto": bool(it.get("auto")),
            }
            if kind == "packing":
                bid = str(it.get("bag_id") or "").strip()
                row["bag_id"] = bid if bid in bag_ids else ""
                try:
                    weight_g = int(round(float(it.get("weight_g") or 0)))
                except (TypeError, ValueError):
                    weight_g = 0
                row["weight_g"] = max(0, min(50000, weight_g))
            if cid:
                seen_id.add(cid)
            seen_text.add(text)
            items.append(row)
        _assign_ids(items, prefix)
        out[kind] = items
    plan["lists"] = out
    return out


def summarize(plan):
    norm = normalize(plan)
    out = {}
    for kind in KINDS:
        items = norm.get(kind) or []
        out[kind] = {"total": len(items), "done": sum(1 for x in items if x.get("done"))}
    return out


# ---------------- 生成规则（纯函数） ----------------

def _days_of(plan):
    return plan.get("days") or []


def _days_count(plan):
    try:
        n = int(plan.get("days_count") or 0)
    except (TypeError, ValueError):
        n = 0
    return n or max(1, len(_days_of(plan)))


def _weather_flags(plan):
    rain = snow = False
    tmin = tmax = None
    for d in _days_of(plan):
        try:
            rp = float(d.get("rain_prob") or 0)
        except (TypeError, ValueError):
            rp = 0
        text = str(d.get("weather") or "")
        if rp >= 60 or "雨" in text:
            rain = True
        if "雪" in text:
            snow = True
        for key, is_min in (("tmin", True), ("tmax", False)):
            try:
                val = float(d.get(key))
            except (TypeError, ValueError):
                continue
            if is_min:
                tmin = val if tmin is None else min(tmin, val)
            else:
                tmax = val if tmax is None else max(tmax, val)
    return {"rain": rain, "snow": snow, "tmin": tmin, "tmax": tmax}


def _tag_hit(combined, keywords):
    return any(kw in text for text in combined for kw in keywords)


def suggest(plan, kind, opts=None):
    """按天数、天气、兴趣/场景标签与交通住宿状态，生成候选条目（不去重，交给 merge）。"""
    opts = opts or {}
    plan = plan if isinstance(plan, dict) else {}
    tags = [str(x).strip() for x in (opts.get("tags") or []) if str(x).strip()]
    combined = tags + [str(x) for x in (plan.get("interests") or [])]
    out = []

    def add(text, cat, qty=1, note=""):
        out.append({"text": text, "cat": cat, "qty": qty, "note": note, "auto": True})

    if kind == "packing":
        n = _days_count(plan)
        add("身份证", "证件")
        add("少量现金 / 银行卡", "证件")
        for text in ("手机充电器", "充电宝", "数据线"):
            add(text, "电子")
        for text in ("牙刷牙膏", "毛巾", "防晒霜"):
            add(text, "洗护")
        for text in ("常用药", "创可贴"):
            add(text, "药品")
        for text in ("纸巾", "水杯"):
            add(text, "其他")
        clothes = ("换洗衣物（%d 套）" % (n - 1)) if n >= 3 else "换洗衣物（1–2 套）"
        add(clothes, "衣物")

        wx = _weather_flags(plan)
        if wx["rain"]:
            add("雨伞或雨衣", "其他", note="行程有雨天")
            add("防水鞋套", "其他", note="行程有雨天")
        if wx["tmin"] is not None and wx["tmin"] <= 10:
            add("保暖外套", "衣物", note="最低 %s℃" % (int(wx["tmin"]) if wx["tmin"] == int(wx["tmin"]) else wx["tmin"]))
        if wx["tmax"] is not None and wx["tmax"] >= 30:
            add("遮阳帽", "其他", note="最高 %s℃" % (int(wx["tmax"]) if wx["tmax"] == int(wx["tmax"]) else wx["tmax"]))
        if wx["snow"]:
            add("防滑雪地靴", "衣物")
            add("手套围巾", "衣物")

        if _tag_hit(combined, ("爬山", "徒步", "登山")):
            add("舒适运动鞋", "衣物")
            add("登山杖", "其他")
        if _tag_hit(combined, ("海滨", "海岛", "海边", "玩水")):
            add("泳衣", "衣物")
            add("拖鞋", "衣物")
        if _tag_hit(combined, ("温泉",)):
            add("泳衣", "衣物")
        if _tag_hit(combined, ("拍照", "摄影")):
            add("相机 / 备用电池", "电子")
        if _tag_hit(combined, ("亲子", "带小孩")):
            add("儿童证件", "证件")
            add("儿童常用药", "药品")
        if _tag_hit(combined, ("商务", "出差")):
            for text, cat in (("笔记本电脑", "电子"), ("充电器", "电子"),
                              ("正装 / 衬衫", "衣物"), ("名片", "其他")):
                add(text, cat)
        if _tag_hit(combined, ("购物",)):
            add("折叠购物袋", "其他")
        return out

    if kind == "todo":
        add("核对身份证与车票/机票信息", "证件")
        add("把行程发给同行人", "行程")
        labels = {"in": "去程", "out": "返程", "x": "城际"}
        for b in plan.get("bookings") or []:
            if not isinstance(b, dict) or b.get("status") == "cancelled":
                continue
            label = labels.get(b.get("kind"), "城际")
            frm, to = str(b.get("from") or "").strip(), str(b.get("to") or "").strip()
            if b.get("status") == "todo":
                if frm and to:
                    add("预订%s%s：%s → %s" % (label, b.get("mode") or "", frm, to), "预订")
                else:
                    add("确认交通票务", "预订")
            elif b.get("status") == "confirmed" and str(b.get("confirm") or "").strip():
                add("保存%s确认号：%s" % (label, str(b.get("confirm")).strip()), "行程")
        hotel = plan.get("hotel") or {}
        if not str(hotel.get("name") or "").strip():
            add("预订住宿", "住宿")
        elif not str(hotel.get("confirm") or "").strip():
            add("确认住宿订单", "住宿")
        for d in _days_of(plan):
            try:
                rp = float(d.get("rain_prob") or 0)
            except (TypeError, ValueError):
                rp = 0
            if rp >= 60:
                add("出发前 1 天再看一次天气，调整雨具和衣物", "行程")
                break
        return out

    return out


def merge(plan, kind, items, travelers=None):
    """把候选条目并进 plan.lists[kind]，按 text 去重；返回 (新增数, 跳过数)。"""
    norm = normalize(plan)
    if kind not in KINDS:
        return 0, len(items or [])
    existing = norm[kind]
    texts = {x["text"] for x in existing}
    travelers = [str(x).strip() for x in (travelers or []) if str(x).strip()]
    single = travelers[0] if len(travelers) == 1 else ""
    added, skipped = 0, 0
    for cand in items or []:
        text = _clean_text((cand or {}).get("text"))
        if not text:
            skipped += 1
            continue
        if text in texts or len(existing) >= MAX_ITEMS:
            skipped += 1
            continue
        item = {
            "id": "",
            "text": text,
            "cat": _kind_cat(kind, (cand or {}).get("cat")),
            "qty": _norm_qty((cand or {}).get("qty")),
            "assignee": single,
            "done": False,
            "note": _clean_text((cand or {}).get("note"), 140),
            "auto": True,
        }
        existing.append(item)
        texts.add(text)
        added += 1
    normalize(plan)
    return added, skipped


# ---------------- 模板与箱包（B11） ----------------

def snapshot_items(plan, kind):
    """取当前清单快照存模板：只留 text/cat/qty/weight_g（仅 packing）/note。"""
    norm = normalize(plan)
    if kind not in KINDS:
        return []
    out = []
    for it in (norm.get(kind) or [])[:MAX_ITEMS]:
        row = {"text": it["text"], "cat": it["cat"], "qty": it["qty"],
               "note": it.get("note") or ""}
        if kind == "packing":
            row["weight_g"] = int(it.get("weight_g") or 0)
        out.append(row)
    return out


def apply_template_items(plan, kind, items):
    """把模板条目并进当前清单：按 text 去重，已有同名条目不动（保留勾选态）。"""
    if kind not in KINDS:
        raise ValueError("模板类型只能是 packing 或 todo")
    norm = normalize(plan)
    existing = norm[kind]
    texts = {x["text"] for x in existing}
    added, skipped = 0, 0
    for cand in items or []:
        if not isinstance(cand, dict):
            skipped += 1
            continue
        text = _clean_text(cand.get("text"))
        if not text or text in texts or len(existing) >= MAX_ITEMS:
            skipped += 1
            continue
        row = {
            "id": "", "text": text, "cat": _kind_cat(kind, cand.get("cat")),
            "qty": _norm_qty(cand.get("qty")), "assignee": "", "done": False,
            "note": _clean_text(cand.get("note"), 140), "auto": False,
        }
        if kind == "packing":
            try:
                weight_g = int(round(float(cand.get("weight_g") or 0)))
            except (TypeError, ValueError):
                weight_g = 0
            row["bag_id"] = ""
            row["weight_g"] = max(0, min(50000, weight_g))
        existing.append(row)
        texts.add(text)
        added += 1
    normalize(plan)
    return added, skipped


def weight_summary(plan):
    """按 weight_g × qty 汇总总重、分箱重与超限（含已备与未备）。"""
    norm = normalize(plan)
    bags = norm.get("bags") or []
    per = {b["id"]: 0 for b in bags}
    unbagged, total = 0, 0
    for it in norm.get("packing") or []:
        w = int(it.get("weight_g") or 0) * int(it.get("qty") or 1)
        total += w
        bid = it.get("bag_id") or ""
        if bid in per:
            per[bid] += w
        else:
            unbagged += w
    out_bags = []
    for b in bags:
        used = per.get(b["id"], 0)
        limit_g = int(b.get("limit_g") or 0)
        over_g = max(0, used - limit_g) if limit_g > 0 else 0
        out_bags.append({"id": b["id"], "name": b["name"], "limit_g": limit_g,
                         "used_g": used, "over_g": over_g, "over": bool(over_g > 0)})
    return {"bags": out_bags, "unbagged_g": unbagged, "total_g": total}


# ---------------- 条目操作（工具与单测用） ----------------

def _find(plan, kind, text=None, cid=None):
    for it in plan["lists"][kind]:
        if cid and it.get("id") == str(cid):
            return it
        if text is not None and it.get("text") == _clean_text(text):
            return it
    return None


def add_item(plan, kind, text, cat=None, qty=1, note="", assignee=""):
    if kind not in KINDS:
        raise ValueError("清单类型只能是 packing 或 todo")
    normalize(plan)
    text = _clean_text(text)
    if not text:
        raise ValueError("清单内容不能为空")
    if _find(plan, kind, text=text):
        raise ValueError("清单里已经有这一项了：%s" % text)
    if len(plan["lists"][kind]) >= MAX_ITEMS:
        raise ValueError("这个清单已经到 %d 项上限" % MAX_ITEMS)
    item = {
        "id": "", "text": text, "cat": _kind_cat(kind, cat), "qty": _norm_qty(qty),
        "assignee": _clean_text(assignee, 20), "done": False,
        "note": _clean_text(note, 140), "auto": False,
    }
    plan["lists"][kind].append(item)
    normalize(plan)
    return _find(plan, kind, text=text)


def _targets(plan, kind, text=None, texts=None, ids=None):
    """把 text/texts/ids 归到命中的条目；返回 (命中列表, 未命中文本列表)。"""
    kinds = [kind] if kind in KINDS else list(KINDS)
    hit, misses = [], []
    for t in ([text] if text else []) + list(texts or []):
        t = _clean_text(t)
        if not t:
            continue
        found = next((it for k in kinds for it in plan["lists"][k] if it["text"] == t), None)
        if found:
            hit.append(found)
        else:
            misses.append(t)
    for cid in ids or []:
        cid = str(cid or "").strip()
        if not cid:
            continue
        found = next((it for k in kinds for it in plan["lists"][k] if it["id"] == cid), None)
        if found:
            hit.append(found)
        else:
            misses.append(cid)
    # 去重
    seen, uniq = set(), []
    for it in hit:
        if id(it) not in seen:
            seen.add(id(it))
            uniq.append(it)
    return uniq, misses


def set_done(plan, kind, done, text=None, texts=None, ids=None):
    normalize(plan)
    hit, misses = _targets(plan, kind, text, texts, ids)
    for it in hit:
        it["done"] = bool(done)
    return hit, misses


def remove_items(plan, kind, text=None, texts=None, ids=None):
    normalize(plan)
    hit, misses = _targets(plan, kind, text, texts, ids)
    doomed = {id(it) for it in hit}
    for k in KINDS:
        plan["lists"][k] = [it for it in plan["lists"][k] if id(it) not in doomed]
    return hit, misses


def clear_done(plan, kind="both"):
    normalize(plan)
    kinds = [kind] if kind in KINDS else list(KINDS)
    removed = 0
    for k in kinds:
        before = len(plan["lists"][k])
        plan["lists"][k] = [it for it in plan["lists"][k] if not it.get("done")]
        removed += before - len(plan["lists"][k])
    return removed


_SCHEMA = {
    "type": "object",
    "properties": {
        "edit_token": {"type": "string",
                       "description": "本轮修改令牌，来自「当前行程」摘要末尾的 [本轮修改令牌]"},
        "action": {"type": "string",
                   "enum": ["generate", "add", "check", "uncheck", "remove", "clear_done",
                            "save_template", "apply_template"],
                   "description": "generate 生成初稿 / add 加条目 / check 勾选 / uncheck 取消勾选 / "
                                  "remove 删除条目 / clear_done 清空已完成 / "
                                  "save_template 把当前清单存为模板 / apply_template 套用模板"},
        "kind": {"type": "string", "enum": ["packing", "todo", "both"],
                 "description": "packing 行李清单 / todo 行前待办 / both 两者"},
        "text": {"type": "string", "description": "单个条目文本（add/check/uncheck/remove）"},
        "texts": {"type": "array", "items": {"type": "string"},
                  "description": "多个条目文本（check/uncheck/remove 批量用）"},
        "ids": {"type": "array", "items": {"type": "string"},
                "description": "按条目 id 指定（可选）"},
        "category": {"type": "string", "description": "add 时的分类；不传用「其他」"},
        "qty": {"type": "integer", "description": "add 时的数量，默认 1"},
        "note": {"type": "string", "description": "add 时的备注"},
        "travelers": {"type": "array", "items": {"type": "string"},
                      "description": "generate 时的同行人；只有一人时新条目会指派给他"},
        "tags": {"type": "array", "items": {"type": "string"},
                 "description": "generate 时的场景标签：海边 / 爬山 / 亲子 / 商务 等"},
        "name": {"type": "string",
                 "description": "模板名（save_template 必填，1–20 字；apply_template 按名字找模板）"},
        "template_id": {"type": "integer", "description": "模板 id（apply_template 可选）"},
    },
    "required": ["edit_token", "action"],
}


@register("lists.edit",
          "修改这份行程的清单：生成行李清单或行前待办初稿（generate）、加条目（add）、"
          "勾选/取消勾选（check/uncheck）、删除（remove）、清空已完成（clear_done）、"
          "把当前清单存为模板（save_template）、套用模板（apply_template）。"
          "生成时用户提到同行人或场景（带爸妈、海边、爬山、商务）要传 travelers / tags；"
          "存/套模板时名字用用户原话，kind 传 packing 或 todo；"
          "回复只说新增了什么、依据（天气/天数/未订票）或新增/跳过项数，不超过 5 行；"
          "清单只是提醒，绝不能说「已买好 / 已订好」。",
          _SCHEMA)
def edit(edit_token, action, kind=None, text=None, texts=None, ids=None,
         category=None, qty=None, note=None, travelers=None, tags=None,
         name=None, template_id=None):
    scope = db.get_edit_scope(edit_token)
    if not scope:
        raise ToolError("修改令牌无效或已过期，请让用户重新发起这一轮")
    trip = db.get_trip(scope["trip_id"], scope["user_id"])
    if not trip or not trip.get("plan"):
        raise ToolError("这份行程不存在或已被删除")
    plan = copy.deepcopy(trip["plan"])
    bookings_mod.ensure(plan)
    normalize(plan)

    if kind not in (None, "", "both") and kind not in KINDS:
        raise ToolError("kind 只能是 packing / todo / both")

    def fail_misses(misses):
        if misses:
            return "；没找到：" + "、".join(misses[:5])
        return ""

    if action == "save_template":
        if kind not in KINDS:
            raise ToolError("存模板需要指定 kind=packing 或 kind=todo")
        raw_name = str(name or "").strip()
        if not raw_name or len(raw_name) > 20:
            raise ToolError("模板名称需为 1–20 个字")
        items = snapshot_items(plan, kind)
        if not items:
            raise ToolError("当前清单是空的，没有可存的内容")
        try:
            saved = db.save_template(scope["user_id"], raw_name, kind, items)
        except ValueError as e:
            raise ToolError(str(e))
        verb = "已更新模板" if saved.get("updated") else "已存为模板"
        msg = "%s「%s」，共 %d 项" % (verb, raw_name, len(items))
        return {"plan": plan, "section": "lists", "message": msg,
                "template": dict(saved, count=len(saved.get("items") or []))}

    if action == "apply_template":
        tmpl = None
        if template_id not in (None, ""):
            try:
                tmpl = db.get_template(int(template_id), scope["user_id"])
            except (TypeError, ValueError):
                tmpl = None
            if not tmpl:
                raise ToolError("找不到这个模板（可能已被删除）")
        else:
            tname = str(name or "").strip()
            if not tname:
                raise ToolError("要套用哪个模板？缺少 name 或 template_id")
            k = kind if kind in KINDS else None
            cands = [t for t in db.list_templates(scope["user_id"], k) if t.get("name") == tname]
            if not cands:
                avail = [t.get("name") for t in db.list_templates(scope["user_id"], k)]
                hint = ("；可用模板：" + "、".join(avail[:10])) if avail else "；还没有保存过模板"
                raise ToolError("找不到模板「%s」%s" % (tname, hint))
            tmpl = cands[0]
        added, skipped = apply_template_items(plan, tmpl.get("kind"), tmpl.get("items") or [])
        normalize(plan)
        label = "行李清单" if tmpl.get("kind") == "packing" else "行前待办"
        msg = "已套用模板「%s」到%s：加入 %d 项，跳过重复 %d 项" % (
            tmpl.get("name"), label, added, skipped)
        return {"plan": plan, "section": "lists", "message": msg,
                "added": added, "skipped": skipped}

    if action == "generate":
        kinds = list(KINDS) if kind in (None, "", "both") else [kind]
        added = {"packing": 0, "todo": 0}
        skipped_total = 0
        for k in kinds:
            cands = suggest(plan, k, {"tags": tags or [], "travelers": travelers or []})
            n, sk = merge(plan, k, cands, travelers)
            added[k] = n
            skipped_total += sk
        total = added["packing"] + added["todo"]
        if total:
            bases = [x for x in (tags or []) if str(x).strip()] or ["天数", "天气与行程"]
            msg = "已加入 %d 项（按%s），已有项不重复" % (total, " / ".join(bases))
        else:
            msg = "清单已够全，没有新增"
        return {"plan": plan, "section": "lists", "message": msg,
                "added": added, "skipped": skipped_total}

    if action == "add":
        if kind not in KINDS:
            raise ToolError("add 需要指定 kind=packing 或 kind=todo")
        targets = ([text] if text is not None else []) + list(texts or [])
        targets = [_clean_text(t) for t in targets if _clean_text(t)]
        if not targets:
            raise ToolError("要加什么条目？缺少 text")
        added, dups = [], []
        for t in targets:
            try:
                item = add_item(plan, kind, t, category, qty or 1, note or "")
                added.append(item["text"])
            except ValueError as e:
                if "已经有这一项" in str(e):
                    dups.append(t)
                else:
                    raise ToolError(str(e))
        if not added:
            raise ToolError("清单里已经有这一项了：%s" % "、".join(dups[:5]))
        label = "行李清单" if kind == "packing" else "行前待办"
        msg = "已加入%s %d 项：%s" % (label, len(added), "、".join(added[:6]))
        if len(added) > 6:
            msg += " 等"
        return {"plan": plan, "section": "lists", "message": msg}

    if action in ("check", "uncheck"):
        hit, misses = set_done(plan, kind, action == "check", text, texts, ids)
        if not hit:
            raise ToolError("清单里没找到要操作的条目" + fail_misses(misses))
        verb = "已勾选" if action == "check" else "已取消勾选"
        msg = "%s %d 项：%s" % (verb, len(hit), "、".join(it["text"] for it in hit[:6]))
        if len(hit) > 6:
            msg += " 等"
        return {"plan": plan, "section": "lists", "message": msg + fail_misses(misses)}

    if action == "remove":
        hit, misses = remove_items(plan, kind, text, texts, ids)
        if not hit:
            raise ToolError("清单里没找到要删除的条目" + fail_misses(misses))
        msg = "已从清单删除 %d 项：%s" % (len(hit), "、".join(it["text"] for it in hit[:6]))
        if len(hit) > 6:
            msg += " 等"
        return {"plan": plan, "section": "lists", "message": msg + fail_misses(misses)}

    if action == "clear_done":
        removed = clear_done(plan, kind or "both")
        if not removed:
            msg = "当前没有已完成的条目"
        else:
            msg = "已清空 %d 项已完成的条目" % removed
        return {"plan": plan, "section": "lists", "message": msg}

    raise ToolError("不支持的清单操作：%s" % action)
