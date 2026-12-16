# -*- coding: utf-8 -*-
"""费用簿：预算、预计与实际花费的归一化、增改删与汇总。

纯函数，不碰网络与数据库：接口层、工具层和单元测试共用同一套口径。
"""
import copy
import time

import db
from ..registry import ToolError, register
from . import bookings, fx

CURRENCIES = fx.CURRENCIES
CATEGORIES = ("餐饮", "住宿", "交通", "门票", "购物", "其他")
CATEGORY_ORDER = ("门票", "住宿", "餐饮", "交通", "购物", "其他")
PLANNED_CATS = ("门票", "住宿", "餐饮", "交通")
MAX_AMOUNT = 999999
MAX_BUDGET = 99999999
DAY_WITHOUT = None


class CostError(ValueError):
    """接口层可直接回 400 的可读错误。"""


def _now():
    return time.strftime("%Y-%m-%d %H:%M")


def _num(value, label="金额"):
    if isinstance(value, bool) or value is None:
        raise CostError("%s必须是数字" % label)
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise CostError("%s必须是数字" % label)
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise CostError("%s必须是数字" % label)
    if num != num or num in (float("inf"), float("-inf")):
        raise CostError("%s必须是数字" % label)
    return num


def parse_amount(value):
    num = _num(value)
    if num <= 0:
        raise CostError("金额必须是大于 0 的数字")
    if num > MAX_AMOUNT:
        raise CostError("金额超出上限（最多 %d）" % MAX_AMOUNT)
    return round(num, 2)


def _clean_day(raw, plan):
    """归属天：1..days_count 或 None（未指定）；坏值归 None。"""
    if raw in (None, "", "none", "null", "未指定"):
        return None
    try:
        day = int(raw)
    except (TypeError, ValueError):
        return None
    days = plan.get("days") or []
    valid = {int(d.get("index") or i + 1) for i, d in enumerate(days)}
    return day if day in valid else None


def _text(value, limit):
    return str(value or "").strip()[:limit]


def parse_rate(value):
    """外币汇率：0 < rate <= 100000，保留 6 位小数。"""
    num = _num(value, "汇率")
    if num <= 0 or num > 100000:
        raise CostError("汇率必须大于 0 且不超过 100000")
    return round(num, 6)


def _date_text(value):
    text = str(value or "").strip()[:10]
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        return text
    return ""


def _valid_rate(value):
    try:
        return 0 < float(value) <= 100000
    except (TypeError, ValueError):
        return False


def validate_currency(raw):
    """接口层校验（400）；返回质检后的 (currency, rate, source, at)。"""
    raw = raw or {}
    cur = str(raw.get("currency") or "CNY").strip().upper() or "CNY"
    if cur not in CURRENCIES:
        raise CostError("不支持的币种：%s" % (raw.get("currency") or cur))
    if cur == "CNY":
        return "CNY", 1.0, "fixed", ""
    if raw.get("rate") in (None, ""):
        raise CostError("外币（%s）需要有效汇率" % cur)
    rate = parse_rate(raw.get("rate"))
    src = raw.get("rate_source")
    if src not in ("frankfurter", "manual"):
        src = "manual"
    at = _date_text(raw.get("rate_at")) if src == "frankfurter" else ""
    return cur, rate, src, at


def _canonical(plan, raw, used_ids, booking_ids, seen_booking):
    """单条归一化；不合法返回 None（读取时静默丢弃脏数据）。"""
    if not isinstance(raw, dict):
        return None
    try:
        amount = parse_amount(raw.get("amount"))
    except CostError:
        return None
    cur = str(raw.get("currency") or "CNY").strip().upper() or "CNY"
    if cur not in CURRENCIES:
        return None
    if cur == "CNY":
        rate, src, rate_at = 1.0, "fixed", ""
    else:
        try:
            rate = parse_rate(raw.get("rate"))
        except CostError:
            return None
        src = raw.get("rate_source") if raw.get("rate_source") in ("frankfurter", "manual") else "manual"
        rate_at = _date_text(raw.get("rate_at")) if src == "frankfurter" else ""
    category = raw.get("category")
    if category not in CATEGORIES:
        category = "其他"
    title = _text(raw.get("title"), 40) or category
    cid = str(raw.get("id") or "").strip()
    if not cid or cid in used_ids:
        cid = ""
    bid = str(raw.get("booking_id") or "").strip()
    if not bid or bid not in booking_ids or bid in seen_booking:
        bid = ""
    else:
        seen_booking.add(bid)
    at = _text(raw.get("at"), 16)
    if len(at) != 16 or at[4] != "-" or at[13] != ":":
        at = _now()
    return {
        "id": cid,
        "day": _clean_day(raw.get("day"), plan),
        "category": category,
        "title": title,
        "amount": amount,
        "currency": cur,
        "rate": rate,
        "rate_source": src,
        "rate_at": rate_at,
        "note": _text(raw.get("note"), 140),
        "booking_id": bid,
        "at": at,
    }


def _assign_ids(items):
    used = {it["id"] for it in items if it.get("id")}
    n = 1
    for it in items:
        if it.get("id"):
            continue
        while "c%d" % n in used:
            n += 1
        it["id"] = "c%d" % n
        used.add(it["id"])


def _sort(items):
    def key(pair):
        pos, it = pair
        cid = str(it.get("id") or "")
        digits = "".join(ch for ch in cid if ch.isdigit())
        day = it.get("day")
        return (day is None, day or 0, int(digits) if digits else 10 ** 9, pos)
    return [it for _pos, it in sorted(enumerate(items), key=key)]


def normalize(plan):
    """就地补全 plan.costs 并返回它；旧数据/脏数据都在这里收口。"""
    if not isinstance(plan, dict):
        plan = {}
    costs = plan.get("costs") if isinstance(plan.get("costs"), dict) else {}
    raw = costs.get("items") if isinstance(costs.get("items"), list) else []
    booking_ids = [str(b.get("id")) for b in (plan.get("bookings") or [])
                   if isinstance(b, dict) and b.get("id")]
    items, used, seen_booking = [], set(), set()
    for it in raw:
        cur = _canonical(plan, it, used, booking_ids, seen_booking)
        if cur is None:
            continue
        items.append(cur)
        if cur["id"]:
            used.add(cur["id"])
    _assign_ids(items)
    plan["costs"] = {"items": _sort(items)}
    return plan["costs"]


def intercity_total(plan):
    """未取消的城际票价合计（人民币，整数元）。"""
    total = 0
    for b in (plan or {}).get("bookings") or []:
        if not isinstance(b, dict) or b.get("status") == "cancelled":
            continue
        try:
            total += int(round(float(b.get("price") or 0)))
        except (TypeError, ValueError):
            continue
    return total


def _planned(plan, summary=None):
    s = summary if summary is not None else ((plan or {}).get("summary") or {})
    ticket = int(s.get("ticket_cost") or 0)
    hotel = int(s.get("hotel_cost") or 0)
    food = int(s.get("food_cost") or 0)
    local = int(s.get("transport_cost") or 0)
    intercity = intercity_total(plan)
    transport = local + intercity
    return {
        "ticket": ticket, "hotel": hotel, "food": food,
        "transport_local": local, "intercity": intercity,
        "transport": transport, "total": ticket + hotel + food + transport,
    }


def summarize(plan):
    """预计（含城际）、实际（分类/按天）、预算对照。数字均按人民币口径。"""
    plan = plan if isinstance(plan, dict) else {}
    normalize(plan)
    s = plan.get("summary") or {}
    planned = _planned(plan, s)
    items = []
    by_cat = {c: 0.0 for c in CATEGORY_ORDER}
    by_day = {}
    total = 0.0
    for it in plan["costs"]["items"]:
        row = dict(it)
        row["base_amount"] = round(float(it["amount"]) * float(it.get("rate") or 1), 2)
        items.append(row)
        amt = row["base_amount"]
        by_cat[row["category"]] = round(by_cat.get(row["category"], 0) + amt, 2)
        key = str(row["day"]) if row.get("day") is not None else "none"
        by_day[key] = round(by_day.get(key, 0) + amt, 2)
        total += amt
    total = round(total, 2)

    budget = s.get("budget")
    try:
        budget = float(budget) if budget not in (None, "") else None
    except (TypeError, ValueError):
        budget = None

    planned_cat = {
        "门票": planned["ticket"], "住宿": planned["hotel"],
        "餐饮": planned["food"], "交通": planned["transport"],
    }
    rows = []
    for cat in CATEGORY_ORDER:
        p = planned_cat.get(cat)
        a = by_cat.get(cat, 0)
        rows.append({
            "category": cat,
            "planned": p,
            "actual": round(a, 2),
            "diff": round(p - a, 2) if p is not None else None,
        })
    out = {
        "budget": budget,
        "planned": planned,
        "actual": {
            "total": total, "count": len(items),
            "by_category": by_cat, "by_day": by_day, "items": items,
        },
        "rows": rows,
        "remaining": round(budget - total, 2) if budget is not None else None,
    }
    if budget is not None:
        out["over"] = {
            "actual": round(max(0.0, total - budget), 2),
            "planned": round(max(0.0, planned["total"] - budget), 2),
        }
        out["pct"] = {
            "actual": round(total / budget * 100, 1) if budget else 0,
            "planned": round(planned["total"] / budget * 100, 1) if budget else 0,
        }
    return out


def _next_id(plan):
    used = {it.get("id") for it in (plan.get("costs") or {}).get("items") or []}
    n = 1
    while "c%d" % n in used:
        n += 1
    return "c%d" % n


def add(plan, data):
    """新增一笔；金额/分类等校验不通过抛 CostError。"""
    normalize(plan)
    data = data or {}
    amount = parse_amount(data.get("amount"))
    category = data.get("category") if data.get("category") in CATEGORIES else (
        "其他" if data.get("category") else "餐饮")
    day = _clean_day(data.get("day"), plan)
    if data.get("day") not in (None, "") and day is None:
        raise CostError("归属天不在行程天数范围内")
    bid = str(data.get("booking_id") or "").strip()
    if bid:
        ids = {str(b.get("id")) for b in plan.get("bookings") or [] if isinstance(b, dict)}
        if bid not in ids:
            raise CostError("找不到要关联的预订：%s" % bid)
        if any(it.get("booking_id") == bid for it in plan["costs"]["items"]):
            raise CostError("这笔预订已经记过支出，不重复记账")
    cur, rate, src, rate_at = validate_currency({
        "currency": data.get("currency"),
        "rate": data.get("rate"),
        "rate_source": data.get("rate_source"),
        "rate_at": data.get("rate_at"),
    })
    item = {
        "id": _next_id(plan),
        "day": day,
        "category": category,
        "title": _text(data.get("title"), 40) or category,
        "amount": amount,
        "currency": cur,
        "rate": rate,
        "rate_source": src,
        "rate_at": rate_at,
        "note": _text(data.get("note"), 140),
        "booking_id": bid,
        "at": _now(),
    }
    plan["costs"]["items"].append(item)
    plan["costs"]["items"] = _sort(plan["costs"]["items"])
    return item


def _find(plan, cid):
    for it in plan["costs"]["items"]:
        if it.get("id") == str(cid):
            return it
    return None


def update(plan, cid, patch):
    normalize(plan)
    item = _find(plan, cid)
    if not item:
        raise CostError("这笔账不存在：%s" % cid)
    patch = patch or {}
    if "amount" in patch and patch.get("amount") is not None:
        item["amount"] = parse_amount(patch.get("amount"))
    if "category" in patch and patch.get("category") is not None:
        cat = patch.get("category")
        item["category"] = cat if cat in CATEGORIES else "其他"
    if "title" in patch and patch.get("title") is not None:
        item["title"] = _text(patch.get("title"), 40) or item["category"]
    if "note" in patch and patch.get("note") is not None:
        item["note"] = _text(patch.get("note"), 140)
    if "day" in patch:
        raw_day = patch.get("day")
        day = _clean_day(raw_day, plan)
        if raw_day not in (None, "") and day is None:
            raise CostError("归属天不在行程天数范围内")
        item["day"] = day
    if "currency" in patch and patch.get("currency") is not None:
        raw_cur = str(patch.get("currency") or "CNY").strip().upper() or "CNY"
        if raw_cur not in CURRENCIES:
            raise CostError("不支持的币种：%s" % patch.get("currency"))
        old_cur = item.get("currency") or "CNY"
        rate_given = patch.get("rate") not in (None, "")
        if raw_cur == "CNY":
            item["currency"], item["rate"] = "CNY", 1.0
            item["rate_source"], item["rate_at"] = "fixed", ""
        elif rate_given:
            item["currency"] = raw_cur
            item["rate"] = parse_rate(patch.get("rate"))
            src = patch.get("rate_source")
            if src not in ("frankfurter", "manual"):
                src = "manual"
            item["rate_source"] = src
            item["rate_at"] = _date_text(patch.get("rate_at")) if src == "frankfurter" else ""
        elif raw_cur == old_cur and _valid_rate(item.get("rate")):
            item["currency"] = raw_cur   # 币种没变：保留已冻结的汇率
        else:
            raise CostError("外币（%s）需要有效汇率" % raw_cur)
    elif patch.get("rate") not in (None, ""):
        if (item.get("currency") or "CNY") == "CNY":
            item["rate"], item["rate_source"], item["rate_at"] = 1.0, "fixed", ""
        else:
            item["rate"] = parse_rate(patch.get("rate"))
            src = patch.get("rate_source")
            if src not in ("frankfurter", "manual"):
                src = "manual"
            item["rate_source"] = src
            item["rate_at"] = _date_text(patch.get("rate_at")) if src == "frankfurter" else ""
    if "booking_id" in patch and patch.get("booking_id") is not None:
        bid = str(patch.get("booking_id") or "").strip()
        if bid:
            ids = {str(b.get("id")) for b in plan.get("bookings") or [] if isinstance(b, dict)}
            if bid not in ids:
                raise CostError("找不到要关联的预订：%s" % bid)
            if any(x is not item and x.get("booking_id") == bid for x in plan["costs"]["items"]):
                raise CostError("这笔预订已经关联了另一笔支出")
        item["booking_id"] = bid
    plan["costs"]["items"] = _sort(plan["costs"]["items"])
    return _find(plan, cid)


def delete(plan, cid):
    normalize(plan)
    item = _find(plan, cid)
    if not item:
        raise CostError("这笔账不存在：%s" % cid)
    plan["costs"]["items"] = [it for it in plan["costs"]["items"] if it.get("id") != str(cid)]
    return item


def set_budget(plan, budget):
    """改/清预算；非法值抛 CostError。预算为空时清掉 budget 与 budget_ok。"""
    normalize(plan)
    summary = plan.setdefault("summary", {})
    if budget is None or budget == "":
        summary.pop("budget", None)
        summary.pop("budget_ok", None)
        return None
    val = _num(budget, "预算")
    if val < 0:
        raise CostError("预算必须是不小于 0 的数字")
    if val > MAX_BUDGET:
        raise CostError("预算超出上限")
    val = round(val, 2)
    summary["budget"] = int(val) if val == int(val) else val
    summary["budget_ok"] = _planned(plan, summary)["total"] <= val
    return summary["budget"]


def _fmt_money(n):
    n = round(float(n or 0), 2)
    return str(int(n)) if n == int(n) else ("%.2f" % n)


def _amount_text(item):
    cur = item.get("currency") or "CNY"
    amount = item.get("amount") or 0
    if cur == "CNY":
        return "¥%s" % _fmt_money(amount)
    base = round(float(amount) * float(item.get("rate") or 1), 2)
    return "%s %s ≈ ¥%s" % (cur, _fmt_money(amount), _fmt_money(base))


def _rate_note(item):
    if (item.get("currency") or "CNY") == "CNY":
        return ""
    src = {"frankfurter": "Frankfurter", "manual": "手动"}.get(item.get("rate_source"), "手动")
    return "（按 %s，%s）" % (("%g" % float(item.get("rate") or 0)), src)


def _message(action, item=None, budget=None, cleared=False):
    if action == "delete":
        return "已删除这笔账：%s %s" % (item["title"], _amount_text(item))
    if action == "update":
        return "已更新这笔账：%s %s%s" % (item["title"], _amount_text(item), _rate_note(item))
    if action == "add":
        return "已记一笔：%s %s%s" % (item["category"], _amount_text(item), _rate_note(item))
    if action == "set_budget":
        return "预算已清空" if cleared else "预算已设为 ¥%s" % _fmt_money(budget)
    return "费用已更新"


_SCHEMA = {
    "type": "object",
    "properties": {
        "edit_token": {"type": "string",
                       "description": "本轮修改令牌，来自「当前行程」摘要末尾的 [本轮修改令牌]"},
        "action": {"type": "string", "enum": ["add", "update", "delete", "set_budget"],
                   "description": "add 记一笔 / update 改一笔 / delete 删一笔 / set_budget 改预算"},
        "id": {"type": "string", "description": "update / delete 时要改的那笔账 id"},
        "amount": {"type": "number", "description": "金额（元），必须来自用户原话，不能猜"},
        "category": {"type": "string",
                     "description": "餐饮 / 住宿 / 交通 / 门票 / 购物 / 其他，默认餐饮"},
        "title": {"type": "string", "description": "名称或备注，默认用分类名"},
        "day": {"type": "integer", "description": "归属第几天（1 起）；不填表示未指定天"},
        "note": {"type": "string", "description": "备注，≤140 字"},
        "booking_id": {"type": "string", "description": "关联的城际预订 id（把票款记为支出时传）"},
        "budget": {"type": "number", "description": "set_budget 时的新预算；传 null 清空"},
        "currency": {"type": "string", "enum": list(CURRENCIES),
                     "description": "实际花费币种，默认 CNY；用户说美元/港币/日元等要传对应币种"},
        "rate": {"type": "number",
                 "description": "1 外币折合人民币；外币不传则由工具取汇率，取不到会报错让你问用户"},
        "rate_source": {"type": "string", "enum": ["frankfurter", "manual"],
                        "description": "汇率来源（工具自动填，通常不用传）"},
        "rate_at": {"type": "string", "description": "取率日期 YYYY-MM-DD（工具自动填）"},
    },
    "required": ["edit_token", "action"],
}


@register("costs.edit",
          "修改这份行程的费用簿：记一笔实际花费（add）、改一笔（update）、删一笔（delete）、"
          "改/清预算（set_budget）。金额必须来自用户原话，没给就先反问，不能猜；"
          "外币记账传 currency（如 USD/HKD/JPY）：不传 rate 时工具会自动取汇率，"
          "取不到会报错，此时要问用户「1 外币兑多少 CNY」，绝不能自己编汇率；"
          "同一轮只改费用这一块；回复只能说「已记录 / 已记一笔」，绝不能说「已支付 / 已付款」；"
          "外币回复必须带原币金额、约合人民币与汇率来源（如「≈ ¥178.00，按 7.12」）。",
          _SCHEMA)
def edit(edit_token, action, id=None, amount=None, category=None, title=None,
         day=None, note=None, booking_id=None, budget=None, currency=None, rate=None,
         rate_source=None, rate_at=None):
    scope = db.get_edit_scope(edit_token)
    if not scope:
        raise ToolError("修改令牌无效或已过期，请让用户重新发起这一轮")
    trip = db.get_trip(scope["trip_id"], scope["user_id"])
    if not trip or not trip.get("plan"):
        raise ToolError("这份行程不存在或已被删除")
    plan = copy.deepcopy(trip["plan"])
    bookings.ensure(plan)
    normalize(plan)

    def fx_lookup(cur):
        try:
            info = fx.rate_to_cny(cur)
        except fx.FxError as e:
            raise ToolError("%s（请让用户告诉你 1 %s 兑多少 CNY，不要自己猜）" % (e, cur))
        return info["rate"], info["source"], info["at"]

    try:
        if action == "add":
            if amount is None:
                raise ToolError("用户还没说花了多少钱，先问清楚金额再记")
            cur = str(currency or "CNY").strip().upper() or "CNY"
            r_val, s_val, at_val = rate, rate_source, rate_at
            if cur != "CNY" and r_val in (None, ""):
                r_val, s_val, at_val = fx_lookup(cur)
            item = add(plan, {"amount": amount, "category": category, "title": title,
                              "day": day, "note": note, "booking_id": booking_id,
                              "currency": cur, "rate": r_val, "rate_source": s_val,
                              "rate_at": at_val})
            msg = _message("add", item)
        elif action == "update":
            if not id:
                raise ToolError("要改哪一笔？缺少这笔账的 id")
            patch = {k: v for k, v in (("amount", amount), ("category", category),
                                       ("title", title), ("day", day), ("note", note),
                                       ("booking_id", booking_id), ("rate", rate),
                                       ("rate_source", rate_source), ("rate_at", rate_at))
                     if v is not None}
            existing = _find(plan, id)
            if not existing:
                raise ToolError("这笔账不存在：%s" % id)
            if currency is not None:
                patch["currency"] = currency
            cur_new = str((currency if currency is not None else existing.get("currency")) or "CNY").strip().upper() or "CNY"
            if cur_new != "CNY" and rate in (None, ""):
                old_cur = existing.get("currency") or "CNY"
                if old_cur != cur_new or not _valid_rate(existing.get("rate")):
                    r_val, s_val, at_val = fx_lookup(cur_new)
                    patch["rate"], patch["rate_source"], patch["rate_at"] = r_val, s_val, at_val
            item = update(plan, id, patch)
            msg = _message("update", item)
        elif action == "delete":
            if not id:
                raise ToolError("要删哪一笔？缺少这笔账的 id")
            item = delete(plan, id)
            msg = _message("delete", item)
        elif action == "set_budget":
            # 约定：budget 缺省或 null = 清空预算；设置预算传正数
            cleared = budget in (None, "")
            val = set_budget(plan, None if cleared else budget)
            msg = _message("set_budget", budget=val, cleared=cleared)
        else:
            raise ToolError("不支持的费用操作：%s（只支持 add / update / delete / set_budget）" % action)
    except CostError as e:
        raise ToolError(str(e))

    return {"plan": plan, "section": "costs", "message": msg, "costs": summarize(plan)}
