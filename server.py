# -*- coding: utf-8 -*-
"""智行 · 出行规划智能体 —— Web 服务入口（零第三方依赖）。

启动：
    python3 server.py            # http://127.0.0.1:8000
    PORT=8080 python3 server.py  # 换端口
    BIND=0.0.0.0 python3 server.py  # 允许局域网/手机访问（部署到服务器时用）

只用 Python 标准库：
    http.server.ThreadingHTTPServer  —— 多线程 Web 服务
    sqlite3                          —— 数据持久化
    urllib                           —— 调用外部工具与（可选）大模型
这样做的原因写在 docs/需求规格说明书.md 的「非功能需求-可部署性」里：
答辩机房里 pip 装不上包是常态，零依赖意味着 `python3 server.py` 就能跑。
"""
import copy
import json
import mimetypes
import os
import sys
import traceback
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import db  # noqa: E402
from agent import Agent  # noqa: E402
from agent import attachments, guide, health, ics, pi_bridge, titler  # noqa: E402
from mcp import protocol  # noqa: E402
from mcp import registry  # noqa: E402
from mcp.tools import amap_legs as amap_legs_tool  # noqa: E402
from mcp.tools import bookings as bookings_tool  # noqa: E402
from mcp.tools import costs as costs_tool  # noqa: E402
from mcp.tools import fx as fx_tool  # noqa: E402
from mcp.tools import lists as lists_tool  # noqa: E402
from mcp.tools import recalc  # noqa: E402
from mcp.tools import register_all  # noqa: E402
from mcp.tools import sortday as sortday_tool  # noqa: E402
from mcp.tools import itinerary as itinerary_tool  # noqa: E402

AGENT = Agent()
register_all()

DEMO_USER = ("demo", config.DEMO_PASSWORD)


def _mask(secret):
    """脱敏：只回显首尾各 4 位，够用户确认是哪个 Key，又不至于泄漏。"""
    if not secret:
        return ""
    if len(secret) <= 12:
        return secret[:2] + "****"
    return secret[:4] + "****" + secret[-4:]


def _ensure_demo_user():
    """给老师/助教准备一个体验账号，省得他们注册。"""
    uid, err = db.create_user(*DEMO_USER)
    if uid is None and "已存在" not in (err or ""):
        print("[warn] 体验账号创建失败：%s" % err)


def _num_text(n):
    try:
        val = float(n)
    except (TypeError, ValueError):
        return str(n)
    return str(int(val)) if val == int(val) else ("%g" % val)


def _normalize_plan(plan):
    """读取时补齐规范结构（不改库）。"""
    if not isinstance(plan, dict):
        return {}
    bookings_tool.ensure(plan)
    costs_tool.normalize(plan)
    lists_tool.normalize(plan)
    return plan


def _trip_digest(plan, edit_token=None):
    """把当前行程压成一段给模型看的摘要。

    只说「D1 上午开元寺」不够：模型要判断「往后挪半小时会不会撞上关门」，
    必须看到具体时刻和停留时长；Beta 起还要带上交通 / 费用 / 清单，模型才知道
    跨页改了哪一处。
    """
    plan = plan or {}
    s = plan.get("summary") or {}
    lines = ["[当前行程] %s %s 天，%s 起；预算 %s，当前预计 %s 元" % (
        plan.get("destination") or "未定", plan.get("days_count") or 1,
        plan.get("start_date") or "未定", s.get("budget") or "未给", s.get("total_cost") or 0)]
    for day in plan.get("days") or []:
        bits = []
        for a in day.get("attractions") or []:
            if a.get("skipped"):
                continue
            bits.append("%s %s（停留 %s 分）" % (
                a.get("arrival") or a.get("time") or "?", a.get("name") or "",
                a.get("visit_duration") or "?"))
        for m in day.get("meals") or []:
            bits.append("%s %s" % (m.get("time") or "?", m.get("name") or ""))
        lines.append("D%s %s：%s" % (day.get("index"), day.get("date") or "", "；".join(bits)))

    days = plan.get("days") or []
    trip_mode = str(plan.get("local_transport") or "").strip()
    if not trip_mode:
        trip_mode = next((str(d.get("transportation") or "").strip() for d in days
                          if str(d.get("transportation") or "").strip()), "") or "公交"
    tbits = ["市内默认 %s" % trip_mode]
    own = ["D%s %s" % (d.get("index"), str(d.get("transportation") or "").strip())
           for d in days if str(d.get("transportation") or "").strip()]
    if own:
        tbits.append("单独设了 " + "、".join(own))
    leg_n = sum(1 for d in days for a in d.get("attractions") or []
                if str(a.get("transit_manual") or "").strip())
    if leg_n:
        tbits.append("%d 个单段覆盖" % leg_n)
    bks = plan.get("bookings") or []
    if bks:
        kind_lbl = {"in": "去程", "out": "返程", "x": "城际"}
        bsum = "；".join("%s %s %s" % (
            kind_lbl.get(b.get("kind"), "城际"), b.get("mode") or "交通",
            bookings_tool.STATUS.get(b.get("status"), "未订")) for b in bks[:6])
        tbits.append("城际 %d 段（%s）" % (len(bks), bsum))
    else:
        tbits.append("城际 0 段")
    lines.append("[交通] " + "；".join(tbits) + "。")

    cs = costs_tool.summarize(plan)
    pl, ac = cs["planned"], cs["actual"]
    budget = cs.get("budget")
    fbits = ["预算 %s" % (_num_text(budget) if budget is not None else "未设"),
             "预计 %s（含城际 %s）" % (pl["total"], pl["intercity"])]
    if ac["count"]:
        cats = "、".join("%s %s" % (c, _num_text(ac["by_category"].get(c, 0)))
                         for c in costs_tool.CATEGORY_ORDER if ac["by_category"].get(c))
        fbits.append("已记录 %d 笔共 %s 元（%s）" % (ac["count"], _num_text(ac["total"]), cats))
    else:
        fbits.append("已记录 0 笔")
    lines.append("[费用] " + "；".join(fbits) + "。")

    ls = lists_tool.summarize(plan)
    pk, td = ls["packing"], ls["todo"]
    lines.append("[清单] 行李 %d/%d（已备 %d）；行前待办 %d/%d。" % (
        pk["done"], pk["total"], pk["done"], td["done"], td["total"]))
    lines.append("可用 transport.edit / costs.edit / lists.edit 修改以上内容，均需传 edit_token；"
                 "一轮只改用户这轮提到的那一页，别顺手改别的页。")

    lines.append("修改要求：只动用户这次明确提到的部分，其余天和点位保持原样。")
    if edit_token:
        lines.append("[本轮修改令牌] %s" % edit_token)
        lines.append("要改行程安排，调用 itinerary.revise(edit_token=上面那串, day=..., indoor_slot=..., "
                     "remove=[...], add=[...])；要某天顺路排序用 itinerary.sort_day(edit_token, day)；"
                     "要改交通 / 费用 / 清单，分别用 "
                     "transport.edit / costs.edit / lists.edit（同样传 edit_token）。"
                     "不要用 build_plan 重排，重排会把没让改的天也换掉。")
    return "\n".join(lines)


class ClientGone(Exception):
    """浏览器刷新/关页时连接先断，响应写不出去。它不是服务端故障，不该报 500。"""


_GONE = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)


class Handler(BaseHTTPRequestHandler):
    server_version = "Zhixing/" + config.APP_VERSION
    protocol_version = "HTTP/1.1"

    # ---------------- 基础 ----------------
    def log_message(self, fmt, *args):
        sys.stderr.write("%s  %s\n" % (self.log_date_time_string(), fmt % args))

    def _send(self, code, body, content_type="application/json; charset=utf-8", extra_headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store" if content_type.startswith("application/json") else "no-cache")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except _GONE as exc:
            # 写不出去就彻底收工：不再走 500 分支（那条路会再写一次，然后再炸）
            self.close_connection = True
            raise ClientGone() from exc

    def _json(self, obj, code=200, headers=None):
        self._send(code, obj, extra_headers=headers)

    def _error(self, code, message):
        self._json({"ok": False, "error": message}, code)

    def _body(self):
        if getattr(self, "_raw_body", None) is None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                length = 0
            self._raw_body = self.rfile.read(length) if length > 0 else b""
        raw = self._raw_body
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None  # 由调用方返回 400

    def _drain_body(self):
        """没走 _body() 的接口也要把请求体读掉，否则 keep-alive 连接上
        残留的 body 会粘到下一条请求行前面（如 POST /api/logout 后的刷新）。"""
        if getattr(self, "_raw_body", None) is not None:
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            length = 0
        if length > 0:
            try:
                self.rfile.read(length)
            except Exception:  # noqa: BLE001
                self.close_connection = True
        self._raw_body = b""

    def _token(self):
        raw = self.headers.get("Cookie") or ""
        c = SimpleCookie()
        c.load(raw)
        m = c.get("zx_token")
        return m.value if m else None

    def _user(self):
        return db.user_by_token(self._token())

    # ---------------- 路由 ----------------
    def _apply_request_keys(self):
        """登录用户自己在设置页填的 Key / 模型名只作用于当前请求线程。"""
        try:
            user = self._user()
        except Exception:  # noqa: BLE001
            user = None
        config.set_request_env(db.user_settings_get(user["id"]) if user else None)

    def _handle(self, method):
        self._raw_body = None
        try:
            try:
                self._apply_request_keys()
                self._route(method)
            except ClientGone:
                pass  # 客户端先走了，安静收场
            except _GONE:
                self.close_connection = True
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                try:
                    self._error(500, "服务端异常")
                except (ClientGone,) + _GONE:
                    self.close_connection = True
        finally:
            config.clear_request_env()
            self._drain_body()

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_DELETE(self):
        self._handle("DELETE")

    def do_PATCH(self):
        self._handle("PATCH")

    def do_HEAD(self):
        self._handle("GET")

    def _route(self, method):
        path = unquote(urlparse(self.path).path)
        query = parse_qs(urlparse(self.path).query)

        if method == "GET" and (path == "/" or path == "/index.html"):
            return self._static("planner.html")
        if method == "GET" and path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if method == "GET" and path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        if method == "GET" and path.startswith("/share/"):
            return self._shared(path[len("/share/"):])
        if not path.startswith("/api/"):
            return self._error(404, "页面不存在")

        if method == "GET" and path == "/api/health":
            return self._json({"ok": True, "version": config.APP_VERSION})
        if method == "GET" and path == "/api/status":
            pi_ok, pi_reason = pi_bridge.available()
            return self._json({
                "ok": True, "app": config.APP_NAME, "version": config.APP_VERSION,
                "engine": {
                    "llm_enabled": pi_ok,
                    "model": config.PI_MODEL or "pi 内置默认",
                    "provider": "pi",
                    "label": "Pi agent harness（RPC）",
                    "reason": pi_reason,
                },
                "amap": bool(config.AMAP_KEY),
                "tools": len(registry.list_tools()),
                "stats": db.stats(), "recent_calls": registry.recent_calls(8),
            })
        if method == "GET" and path == "/api/tools":
            return self._json({"ok": True, "tools": registry.list_tools()})

        if method == "POST" and path == "/api/mcp":
            return self._mcp()

        if method == "POST" and path == "/api/register":
            if config.DISABLE_SIGNUP:
                return self._error(403, "本站已关闭注册，请使用体验账号登录")
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            uid, err = db.create_user(body.get("username"), body.get("password"))
            if err:
                return self._error(400, err)
            return self._json({"ok": True, "user": {"id": uid, "username": body.get("username")}})

        if method == "POST" and path == "/api/login":
            body = self._body() or {}
            user = db.verify_user(body.get("username"), body.get("password"))
            if not user:
                return self._error(401, "用户名或密码不正确")
            token = db.issue_token(user["id"])
            return self._json({"ok": True, "user": user},
                              headers={"Set-Cookie": "zx_token=%s; Path=/; HttpOnly; Max-Age=604800; SameSite=Lax" % token})

        if method == "POST" and path == "/api/logout":
            token = self._token()
            if token:
                with db._LOCK:  # noqa: SLF001  作业规模，简单处理
                    conn = db._connect()  # noqa: SLF001
                    conn.execute("DELETE FROM tokens WHERE token = ?", (token,))
                    conn.commit()
            return self._json({"ok": True}, headers={"Set-Cookie": "zx_token=; Path=/; Max-Age=0"})

        user = self._user()
        if not user:
            return self._error(401, "未登录")

        if method == "GET" and path == "/api/me":
            return self._json({"ok": True, "user": user})

        # ---------------- 汇率（实际花费多币种）----------------
        if method == "GET" and path == "/api/fx":
            cur = (query.get("currency") or ["CNY"])[0].strip().upper() or "CNY"
            if cur not in fx_tool.CURRENCIES:
                return self._error(400, "不支持的币种：%s" % cur)
            try:
                info = fx_tool.rate_to_cny(cur)
            except fx_tool.FxError as e:
                return self._error(502, str(e))
            return self._json({"ok": True, "base": "CNY", "currency": cur,
                               "rate": info["rate"], "source": info["source"], "at": info["at"]})

        # ---------------- 设置页 ----------------
        if method == "GET" and path == "/api/settings":
            amap = config.AMAP_KEY or ""
            mkey = config.LLM_API_KEY or ""
            return self._json({
                "ok": True,
                "amap_key": _mask(amap), "amap_set": bool(amap),
                "model_key": _mask(mkey), "model_set": bool(mkey),
                "flyai_key": _mask(config.FLYAI_API_KEY or ""), "flyai_set": bool(config.FLYAI_API_KEY),
                "llm_model": config.LLM_MODEL, "pi_model": config.PI_MODEL,
                "provider": config.PI_PROVIDER,
                "engine_ready": pi_bridge.available()[0],
            })

        if method == "POST" and path == "/api/settings":
            body = self._body() or {}
            updates = {}
            for field, env_key in (("amap_key", "AMAP_KEY"),
                                   ("model_key", "DASHSCOPE_API_KEY"),
                                   ("flyai_key", "FLYAI_API_KEY"),
                                   ("pi_model", "PI_MODEL"),
                                   ("llm_model", "LLM_MODEL")):
                val = (body.get(field) or "").strip()
                if val:
                    updates[env_key] = val
            if body.get("model_key"):
                # 抽取记忆的轻量调用走 LLM_API_KEY，两个都写，避免只改一个不生效
                updates["LLM_API_KEY"] = body["model_key"].strip()
            if not updates:
                return self._error(400, "没有要保存的字段")
            # 按账号存，不写服务器 .env：每个用户的 Key 只用于自己的请求
            db.user_settings_set(user["id"], updates)
            config.set_request_env(db.user_settings_get(user["id"]))
            return self._json({"ok": True, "changed": sorted(updates)})

        # ---------------- 长期记忆 ----------------
        if method == "GET" and path == "/api/memories":
            return self._json({"ok": True, "memories": db.memories_get(user["id"])})

        if method == "POST" and path == "/api/memories":
            body = self._body() or {}
            key = (body.get("key") or "").strip()
            val = (body.get("value") or "").strip()
            if not key or not val:
                return self._error(400, "key 和 value 都不能为空")
            db.memory_set(user["id"], key, val, "manual")
            return self._json({"ok": True})

        if method == "POST" and path == "/api/memories/delete":
            body = self._body() or {}
            key = (body.get("key") or "").strip()
            return self._json({"ok": db.memory_del(user["id"], key)})

        if method == "POST" and path == "/api/memories/clear":
            return self._json({"ok": True, "removed": db.memories_clear(user["id"])})

        # ---------------- 行程工作台（Alpha 冲刺 F1）----------------
        if method == "POST" and path == "/api/trips":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            # 只带 pinned：置顶/取消置顶
            if body.get("pinned") is not None and body.get("plan") is None:
                if not db.update_trip_pin(tid, user["id"], bool(body.get("pinned"))):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "pinned": 1 if body.get("pinned") else 0})

            # 只带 title：重命名。历史行程里改名不该顺带重算一遍
            if body.get("title") is not None and body.get("plan") is None:
                title = str(body.get("title") or "").strip()[:60]
                if not title:
                    return self._error(400, "标题不能为空")
                if not db.update_trip_title(tid, user["id"], title):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "title": title})

            plan = body.get("plan")
            if not isinstance(plan, dict) or not plan.get("days"):
                return self._error(400, "没有可保存的行程数据")
            plan = copy.deepcopy(plan)
            bookings_tool.ensure(plan)
            costs_tool.normalize(plan)
            lists_tool.normalize(plan)
            tid = db.create_trip(user["id"], body.get("title"), plan, body.get("session_id"))
            return self._json({"ok": True, "id": tid})

        if method == "GET" and path == "/api/trips":
            return self._json({"ok": True, "trips": db.list_trips(user["id"])})

        if method == "POST" and path == "/api/compare":
            return self._compare()

        # ---------------- 清单模板库（用户级，跨行程复用）----------------
        if method == "GET" and path == "/api/list-templates":
            kind = (query.get("kind") or [None])[0]
            if kind and kind not in ("packing", "todo"):
                return self._error(400, "kind 只能是 packing / todo")
            rows = db.list_templates(user["id"], kind)
            return self._json({"ok": True, "templates": [
                {"id": r["id"], "name": r["name"], "kind": r["kind"], "items": r["items"],
                 "count": len(r["items"]), "created_at": r["created_at"],
                 "updated_at": r["updated_at"]} for r in rows]})

        if path.startswith("/api/list-templates/") and method == "DELETE":
            parts = path.strip("/").split("/")
            try:
                tpl_id = int(parts[2])
            except (IndexError, ValueError):
                return self._error(400, "模板 id 不合法")
            if not db.delete_template(tpl_id, user["id"]):
                return self._error(404, "模板不存在")
            return self._json({"ok": True, "id": tpl_id})

        if path.startswith("/api/trips/"):
            return self._trip_route(method, path, user)

        # ---------------- 打断 ----------------
        if method == "POST" and path == "/api/chat/abort":
            body = self._body() or {}
            return self._json({"ok": True, "aborted": pi_bridge.abort(body.get("session_id"))})

        # ---------------- 附件上传 ----------------
        if method == "POST" and path == "/api/upload":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            if not body.get("data"):
                return self._error(400, "没有文件内容")
            try:
                fpath, ext, size = attachments.save(body.get("name"), body["data"])
                if ext in attachments.IMAGE_EXT:
                    kind = "图片"
                    text = attachments.describe_image(fpath, ext)
                else:
                    kind = "文档"
                    text = attachments.extract_text(fpath, ext)
            except attachments.AttachError as e:
                return self._error(400, str(e))
            except Exception as e:  # noqa: BLE001
                return self._error(400, "处理失败：%s: %s" % (type(e).__name__, e))
            return self._json({
                "ok": True, "name": os.path.basename(fpath), "kind": kind,
                "size": size, "text": (text or "")[:8000],
                "preview": (text or "").strip()[:100],
            })

        # ---------------- 攻略导出 ----------------
        if method == "POST" and path == "/api/guide":
            body = self._body() or {}
            # 只带 pinned：置顶/取消置顶
            if body.get("pinned") is not None and body.get("plan") is None:
                if not db.update_trip_pin(tid, user["id"], bool(body.get("pinned"))):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "pinned": 1 if body.get("pinned") else 0})

            # 只带 title：重命名。历史行程里改名不该顺带重算一遍
            if body.get("title") is not None and body.get("plan") is None:
                title = str(body.get("title") or "").strip()[:60]
                if not title:
                    return self._error(400, "标题不能为空")
                if not db.update_trip_title(tid, user["id"], title):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "title": title})

            plan = body.get("plan")
            if not isinstance(plan, dict) or not plan.get("days"):
                return self._error(400, "没有可导出的行程数据")
            fmt = "docx" if body.get("format") == "docx" else "html"
            try:
                if fmt == "docx":
                    url, dest = guide.save_docx(plan, body.get("title"))
                else:
                    url, dest = guide.save_html(plan, body.get("title"), body.get("highlight"))
            except Exception as e:  # noqa: BLE001
                return self._error(500, "生成失败：%s: %s" % (type(e).__name__, e))
            return self._json({"ok": True, "url": url, "format": fmt,
                               "size": os.path.getsize(dest)})

        if method == "GET" and path == "/api/sessions":
            return self._json({"ok": True, "sessions": db.list_sessions(user["id"])})

        if method == "POST" and path == "/api/sessions":
            sid = db.create_session(user["id"], (self._body() or {}).get("title") or "新对话")
            return self._json({"ok": True, "session": {"id": sid, "title": "新对话"}})

        if path.startswith("/api/sessions/"):
            parts = path.strip("/").split("/")
            try:
                sid = int(parts[2])
            except (IndexError, ValueError):
                return self._error(400, "会话 id 不合法")
            if db.session_owner(sid) != user["id"]:
                return self._error(403, "无权访问该会话")
            if method == "GET" and len(parts) == 4 and parts[3] == "messages":
                return self._json({"ok": True, "messages": db.list_messages(sid)})
            if method == "GET" and len(parts) == 4 and parts[3] == "export":
                return self._export(sid)
            if method == "POST" and len(parts) == 4 and parts[3] == "rename":
                body = self._body() or {}
                title = (body.get("title") or "").strip()
                if not title:
                    return self._error(400, "标题不能为空")
                db.rename_session(sid, user["id"], title[:30])
                return self._json({"ok": True})
            if method == "DELETE" and len(parts) == 3:
                db.delete_session(sid, user["id"])
                return self._json({"ok": True})

        if method == "POST" and path == "/api/chat/stream":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            text = (body.get("message") or "").strip()
            if not text:
                return self._error(400, "消息不能为空")
            if len(text) > 500:
                return self._error(400, "消息太长了，请控制在 500 字以内")
            trip, err = self._load_trip(body, user)
            if err:
                return err
            trip_id = trip["id"] if trip else None
            edit_token = db.create_edit_scope(trip_id, user["id"]) if trip_id else None
            sid = body.get("session_id") or (trip or {}).get("session_id")
            if not sid:
                sid = db.create_session(user["id"])  # 标题由模型首轮后概括，先留空
            else:
                try:
                    sid = int(sid)
                except (TypeError, ValueError):
                    return self._error(400, "会话 id 不合法")
                if db.session_owner(sid) != user["id"]:
                    return self._error(403, "无权访问该会话")
            db.add_message(sid, "user", text)

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            # HTTP/1.1 默认 keep-alive，而流式响应没有 Content-Length，
            # 不主动关连接的话客户端会一直等 EOF。这里明确收尾。
            self.close_connection = True

            def emit(obj):
                self.wfile.write(
                    ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()

            def on_rec(rec):
                """把 Pi 的原始事件压成前端需要的几种，省得前端认 Pi 的协议。"""
                kind = rec.get("type")
                if kind == "agent_start":
                    emit({"t": "stage", "v": "理解你的需求"})
                elif kind == "message_update":
                    ev = rec.get("assistantMessageEvent") or {}
                    if ev.get("type") == "text_delta":
                        emit({"t": "delta", "v": ev.get("delta") or ""})
                elif kind == "tool_execution_start":
                    emit({"t": "tool", "phase": "start",
                          "name": pi_bridge.pretty(rec.get("toolName")),
                          "args": rec.get("args") or {}})
                elif kind == "tool_execution_end":
                    emit({"t": "tool", "phase": "end",
                          "name": pi_bridge.pretty(rec.get("toolName")),
                          "ok": not rec.get("isError"),
                          "ms": int(rec.get("durationMs") or 0)})

            try:
                emit({"t": "hello", "session_id": sid})
                result = AGENT.respond(text, session_id=sid, user_id=user["id"],
                                      stream=on_rec, files=body.get("attachments"),
                                      extra_context=_trip_digest(trip["plan"], edit_token) if trip else None)
                applied = self._apply_trip(user, sid, result, trip_id)
                if applied:
                    result["trip"] = applied
                db.add_message(sid, "assistant", result["reply"], result["steps"], result["cards"])
                sessions = db.list_sessions(user["id"])
                title = next((s["title"] for s in sessions if s["id"] == sid), "新对话")
                fresh = title == "新对话"
                if fresh:
                    db.rename_session(sid, user["id"], text[:18])
                    result["title_pending"] = True
                emit({"t": "done", "result": result, "session_id": sid})
                if fresh:
                    # 截断标题只是占位，模型概括的标题几秒后写库，前端会再拉一次列表
                    titler.name_async(sid, user["id"], text, result["reply"])
            except (BrokenPipeError, ConnectionResetError):
                pass  # 用户中途关页面，正常现象
            except Exception as e:  # noqa: BLE001
                try:
                    emit({"t": "error", "message": "%s: %s" % (type(e).__name__, e)})
                except Exception:  # noqa: BLE001
                    pass
            return

        if method == "POST" and path == "/api/chat":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            text = (body.get("message") or "").strip()
            if not text:
                return self._error(400, "消息不能为空")
            if len(text) > 500:
                return self._error(400, "消息太长了，请控制在 500 字以内")
            trip, err = self._load_trip(body, user)
            if err:
                return err
            trip_id = trip["id"] if trip else None
            edit_token = db.create_edit_scope(trip_id, user["id"]) if trip_id else None
            sid = body.get("session_id") or (trip or {}).get("session_id")
            if not sid:
                sid = db.create_session(user["id"])  # 标题由模型首轮后概括，先留空
            else:
                try:
                    sid = int(sid)
                except (TypeError, ValueError):
                    return self._error(400, "会话 id 不合法")
                if db.session_owner(sid) != user["id"]:
                    return self._error(403, "无权访问该会话")
            db.add_message(sid, "user", text)
            result = AGENT.respond(text, session_id=sid, user_id=user["id"],
                                   files=body.get("attachments"),
                                   extra_context=_trip_digest(trip["plan"], edit_token) if trip else None)
            applied = self._apply_trip(user, sid, result, trip_id)
            if applied:
                result["trip"] = applied
            db.add_message(sid, "assistant", result["reply"], result["steps"], result["cards"])
            sessions = db.list_sessions(user["id"])
            title = next((s["title"] for s in sessions if s["id"] == sid), "新对话")
            fresh = title == "新对话"
            if fresh:
                db.rename_session(sid, user["id"], text[:18])
            result.update({"ok": True, "session_id": sid, "title_pending": fresh})
            if fresh:
                # 先给个临时标题让界面有东西显示，模型概括好的标题后台补上
                titler.name_async(sid, user["id"], text, result["reply"])
            return self._json(result)

        return self._error(404, "接口不存在：%s" % path)

    # ---------------- 行程 ----------------
    def _load_trip(self, body, user):
        """对话里带了 trip_id 就把它取出来；顺带把 403 / 404 分开。

        第二个返回值只用来表示「错误已经发回去了」——_error() 本身返回 None，
        直接拿它当 err 判断会漏掉，继续往下跑。
        """
        raw = (body or {}).get("trip_id")
        if not raw:
            return None, None
        try:
            tid = int(raw)
        except (TypeError, ValueError):
            self._error(400, "行程 id 不合法")
            return None, "sent"
        trip = db.get_trip(tid, user["id"])
        if trip:
            return trip, None
        if db.trip_owner(tid) is not None:
            self._error(403, "无权访问该行程")
        else:
            self._error(404, "行程不存在")
        return None, "sent"

    def _apply_trip(self, user, session_id, result, trip_id):
        """把这一轮工具排出来的行程写回工作台，并算一份逐项差异。

        不在这里调 recompute：重算是给「用户手改顺序」用的；agent 这一轮
        返回的本来就是完整时间轴，再算一遍只会凭空挪时刻、白添几条改动。
        transport / costs / lists 三类卡片只归一化对应 section 后落库，
        不二次重算——工具内部该算的已经算过了。
        """
        cards = result.get("cards") or []
        card, section = None, None
        for c in cards:
            if c.get("type") == "itinerary":
                card = c
                break
        if card is None:
            for c in cards:
                if c.get("type") in ("transport", "costs", "lists") and isinstance(c.get("data"), dict):
                    card = c
                    section = c.get("type")
                    break
        if not card or not isinstance(card.get("data"), dict):
            return None

        if section:
            data = card["data"]
            fresh = copy.deepcopy(data.get("plan") or {})
            if not fresh.get("days"):
                return None
            old = {}
            if trip_id:
                trip = db.get_trip(trip_id, user["id"])
                if not trip:
                    return None
                old = trip["plan"] or {}
            if section == "transport":
                costs_tool.normalize(fresh)
                lists_tool.normalize(fresh)
            elif section == "costs":
                costs_tool.normalize(fresh)
                lists_tool.normalize(fresh)
            else:
                lists_tool.normalize(fresh)
                costs_tool.normalize(fresh)
            change = recalc.item_diff(old, fresh) if old else {
                "added": [], "removed": [], "moved": [], "retimed": [],
                "counts": {"added": 0, "removed": 0, "moved": 0, "retimed": 0}}
            if trip_id:
                db.update_trip_plan(trip_id, user["id"], fresh)
                tid, created = trip_id, False
            else:
                tid = db.create_trip(user["id"], None, fresh, session_id)
                created = True
            return {"id": tid, "plan": fresh, "change": change, "created": created,
                    "section": section, "message": data.get("message") or "",
                    "skipped": [], "saved_at": db.now()}

        # 模型给的是建计划结果：这里过一遍重算，补上 day.mode / 酒店往返段 /
        # 三层交通的生效值，否则新行程打开时这些都得等第一次编辑才出现
        fresh = recalc.recompute(card["data"])
        old = {}
        if trip_id:
            trip = db.get_trip(trip_id, user["id"])
            if not trip:
                return None
            old = trip["plan"] or {}

        fresh["diff"] = recalc.diff_of(old, fresh)
        if trip_id:
            change = recalc.item_diff(old, fresh)
            db.update_trip_plan(trip_id, user["id"], fresh)
            tid = trip_id
            created = False
        else:
            # 第一次生成不是「改动」，别把整份行程报成「新增 6 处」
            change = {"added": [], "removed": [], "moved": [], "retimed": [],
                      "counts": {"added": 0, "removed": 0, "moved": 0, "retimed": 0}}
            tid = db.create_trip(user["id"], None, fresh, session_id)
            created = True
        diff = fresh.get("diff") or {}
        return {"id": tid, "plan": fresh, "change": change, "created": created,
                "message": None if created else diff.get("message"),
                "skipped": [] if created else (diff.get("skipped") or []),
                "saved_at": db.now()}

    def _trip_route(self, method, path, user):
        """路由解析沿用 /api/sessions/{id} 的写法：前缀匹配 + 分割，不另造一套。"""
        parts = path.strip("/").split("/")
        try:
            tid = int(parts[2])
        except (IndexError, ValueError):
            return self._error(400, "行程 id 不合法")

        owner = db.trip_owner(tid)
        if owner is None:
            return self._error(404, "行程不存在")
        if owner != user["id"]:
            return self._error(403, "无权访问该行程")

        tail = parts[3] if len(parts) > 3 else ""

        if not tail and method == "GET":
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = _normalize_plan(copy.deepcopy(trip["plan"] or {}))
            return self._json({"ok": True, "id": trip["id"], "title": trip["title"],
                               "plan": plan, "updated_at": trip["updated_at"],
                               "session_id": trip["session_id"]})

        if not tail and method == "DELETE":
            return self._json({"ok": db.delete_trip(tid, user["id"])})

        if not tail and method == "PATCH":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            # 只带 pinned：置顶/取消置顶
            if body.get("pinned") is not None and body.get("plan") is None:
                if not db.update_trip_pin(tid, user["id"], bool(body.get("pinned"))):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "pinned": 1 if body.get("pinned") else 0})

            # 只带 title：重命名。历史行程里改名不该顺带重算一遍
            if body.get("title") is not None and body.get("plan") is None:
                title = str(body.get("title") or "").strip()[:60]
                if not title:
                    return self._error(400, "标题不能为空")
                if not db.update_trip_title(tid, user["id"], title):
                    return self._error(404, "行程不存在")
                return self._json({"ok": True, "id": tid, "title": title})

            plan = body.get("plan")
            if not isinstance(plan, dict) or not plan.get("days"):
                return self._error(400, "没有可保存的行程数据")
            try:
                fresh = recalc.recompute(plan, transport=body.get("transport"))
            except Exception as e:  # noqa: BLE001
                # 重算失败就不写库：宁可这次保存不生效，也不能落一份时刻错乱的行程
                return self._error(500, "重算失败：%s: %s" % (type(e).__name__, e))
            # 差异要跟「库里的旧版」比，才是用户视角的「我改了什么」；
            # 只跟请求里带来的 plan 比，删除点位这种前端先改完的操作就看不见了
            old = db.get_trip(tid, user["id"])
            skipped = (fresh.get("diff") or {}).get("skipped") or []
            fresh["diff"] = recalc.diff_of((old or {}).get("plan") or {}, fresh, skipped)
            if not db.update_trip_plan(tid, user["id"], fresh):
                return self._error(404, "行程不存在")
            return self._json({"ok": True, "plan": fresh, "diff": fresh.get("diff"),
                               "change": recalc.item_diff((old or {}).get("plan") or {}, fresh)})

        if tail == "sort-day" and method == "POST":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            try:
                day_no = int(body.get("day"))
            except (TypeError, ValueError):
                return self._error(400, "day 必须是天序号")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            try:
                res = sortday_tool.sort_day(plan, day_no)
            except sortday_tool.SortError as e:
                return self._error(400, str(e))
            if not res["changed"]:
                return self._json({"ok": True, "plan": _normalize_plan(plan), "changed": False,
                                   "saved_km": 0, "before": res["before"], "after": res["after"],
                                   "message": res["message"]})
            fresh = recalc.recompute(res["plan"])
            old = trip["plan"] or {}
            fresh["diff"] = recalc.diff_of(old, fresh)
            if not db.update_trip_plan(tid, user["id"], fresh):
                return self._error(404, "行程不存在")
            return self._json({"ok": True, "plan": fresh, "changed": True,
                               "saved_km": res["saved_km"], "before": res["before"],
                               "after": res["after"], "message": res["message"],
                               "change": recalc.item_diff(old, fresh),
                               "diff": fresh.get("diff")})

        if tail == "legs" and len(parts) > 4 and parts[4] == "enrich" and method == "POST":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            if not isinstance(body.get("legs"), list):
                return self._error(400, "legs 必须是数组")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = trip.get("plan") or {}
            legs = body.get("legs")[:80]
            res = amap_legs_tool.enrich_batch(legs, plan.get("destination") or "")
            return self._json({"ok": True, "details": res["details"],
                               "pending": res["pending"], "failed": res["failed"]})

        if tail == "costs" and method == "PATCH":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            bookings_tool.ensure(plan)
            costs_tool.normalize(plan)

            raw = body.get("costs")
            if raw is not None:
                if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
                    return self._error(400, "costs.items 必须是数组")
                items = raw.get("items")
                for it in items:
                    if not isinstance(it, dict):
                        return self._error(400, "账目格式不正确")
                    try:
                        costs_tool.parse_amount(it.get("amount"))
                        costs_tool.validate_currency(it)
                    except costs_tool.CostError as e:
                        return self._error(400, str(e))
                plan["costs"] = {"items": copy.deepcopy(items)}

            if "budget" in body:
                try:
                    costs_tool.set_budget(plan, body.get("budget"))
                except costs_tool.CostError as e:
                    return self._error(400, str(e))

            costs_tool.normalize(plan)
            if "budget" not in body and (plan.get("summary") or {}).get("budget") is not None:
                # items 未改预算时也把 budget_ok 与当前总价对齐
                s = plan.setdefault("summary", {})
                try:
                    s["budget_ok"] = costs_tool.summarize(plan)["planned"]["total"] <= float(s["budget"])
                except (TypeError, ValueError):
                    pass
            if not db.update_trip_plan(tid, user["id"], plan):
                return self._error(404, "行程不存在")
            cs = costs_tool.summarize(plan)
            msg = "已记录 %d 笔，实际合计 ¥%s" % (cs["actual"]["count"], _num_text(cs["actual"]["total"]))
            return self._json({"ok": True, "plan": plan, "costs": cs, "change": msg})

        if tail == "lists" and len(parts) > 4 and parts[4] == "generate" and method == "POST":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            kind = body.get("kind") or "both"
            if kind not in ("packing", "todo", "both"):
                return self._error(400, "kind 只能是 packing / todo / both")
            tags = body.get("tags") or []
            travelers = body.get("travelers") or []
            if not isinstance(tags, list) or not isinstance(travelers, list):
                return self._error(400, "tags 和 travelers 必须是数组")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            bookings_tool.ensure(plan)
            lists_tool.normalize(plan)
            kinds = ["packing", "todo"] if kind == "both" else [kind]
            added = {"packing": 0, "todo": 0}
            skipped = 0
            for k in kinds:
                cands = lists_tool.suggest(plan, k, {"tags": tags, "travelers": travelers})
                n, sk = lists_tool.merge(plan, k, cands, travelers)
                added[k] = n
                skipped += sk
            costs_tool.normalize(plan)
            lists_tool.normalize(plan)
            if not db.update_trip_plan(tid, user["id"], plan):
                return self._error(404, "行程不存在")
            total = added["packing"] + added["todo"]
            if total:
                basis = " / ".join([str(x).strip() for x in tags if str(x).strip()]) or "天数、天气与行程"
                msg = "已加入 %d 项（按%s），已有项不重复" % (total, basis)
            else:
                msg = "清单已够全，没有新增"
            return self._json({"ok": True, "plan": plan, "added": added,
                               "skipped": skipped, "message": msg})

        if tail == "lists" and len(parts) > 4 and parts[4] == "templates" and method == "POST":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            name = str(body.get("name") or "").strip()
            if not name or len(name) > 20:
                return self._error(400, "模板名称需为 1–20 个字")
            kind = body.get("kind")
            if kind not in ("packing", "todo"):
                return self._error(400, "kind 只能是 packing / todo")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            bookings_tool.ensure(plan)
            lists_tool.normalize(plan)
            items = lists_tool.snapshot_items(plan, kind)
            if not items:
                return self._error(400, "当前清单是空的，没有可存的内容")
            try:
                saved = db.save_template(user["id"], name, kind, items)
            except ValueError as e:
                return self._error(400, str(e))
            tpl = {"id": saved["id"], "name": saved["name"], "kind": saved["kind"],
                   "items": saved["items"], "count": len(saved["items"]),
                   "updated_at": saved["updated_at"]}
            return self._json({"ok": True, "template": tpl,
                               "updated": bool(saved.get("updated"))})

        if tail == "lists" and len(parts) > 4 and parts[4] == "apply-template" and method == "POST":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            try:
                tpl_id = int(body.get("template_id"))
            except (TypeError, ValueError):
                return self._error(400, "template_id 必须是整数")
            tmpl = db.get_template(tpl_id, user["id"])
            if not tmpl:
                return self._error(404, "模板不存在")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            bookings_tool.ensure(plan)
            lists_tool.normalize(plan)
            added, skipped = lists_tool.apply_template_items(plan, tmpl["kind"], tmpl["items"])
            costs_tool.normalize(plan)
            lists_tool.normalize(plan)
            if not db.update_trip_plan(tid, user["id"], plan):
                return self._error(404, "行程不存在")
            msg = "已套用模板「%s」：加入 %d 项，跳过重复 %d 项" % (tmpl["name"], added, skipped)
            return self._json({"ok": True, "plan": plan, "added": added,
                               "skipped": skipped, "message": msg})

        if tail == "lists" and method == "PATCH":
            body = self._body()
            if body is None:
                return self._error(400, "请求体不是合法 JSON")
            raw = body.get("lists")
            if not isinstance(raw, dict):
                return self._error(400, "缺少 lists")
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            plan = copy.deepcopy(trip["plan"] or {})
            bookings_tool.ensure(plan)
            lists_tool.normalize(plan)
            for kind in ("packing", "todo"):
                if kind in raw:
                    if not isinstance(raw[kind], list):
                        return self._error(400, "%s 必须是数组" % kind)
                    plan["lists"][kind] = copy.deepcopy(raw[kind])
            if "bags" in raw:
                if not isinstance(raw["bags"], list):
                    return self._error(400, "bags 必须是数组")
                plan["lists"]["bags"] = copy.deepcopy(raw["bags"])
            costs_tool.normalize(plan)
            lists_tool.normalize(plan)
            if not db.update_trip_plan(tid, user["id"], plan):
                return self._error(404, "行程不存在")
            ls = lists_tool.summarize(plan)
            msg = "清单已更新：行李 %d/%d，行前待办 %d/%d" % (
                ls["packing"]["done"], ls["packing"]["total"],
                ls["todo"]["done"], ls["todo"]["total"])
            return self._json({"ok": True, "plan": plan, "lists": ls, "change": msg})

        if tail == "check" and method == "POST":
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            body = self._body() or {}
            result = health.check(trip["plan"], body.get("user_text") or "")
            result.update({"ok": True, "id": tid})
            return self._json(result)

        if tail == "ics" and method == "GET":
            trip = db.get_trip(tid, user["id"])
            if not trip:
                return self._error(404, "行程不存在")
            body = ics.build(trip["plan"], tid)
            return self._send(200, body, "text/calendar; charset=utf-8",
                              {"Content-Disposition": 'attachment; filename="trip-%d.ics"' % tid})

        if tail == "share" and method == "POST":
            token = db.create_share(tid, user["id"])
            return self._json({"ok": True, "token": token, "url": "/share/" + token})

        return self._error(404, "接口不存在：%s" % path)

    def _compare(self):
        """同一句需求排两遍：省钱 vs 省时。串行调用，每次 1-3 秒。"""
        body = self._body() or {}
        dest = (body.get("destination") or "").strip()
        if not dest:
            return self._error(400, "destination 不能为空")
        try:
            days = max(1, min(int(body.get("days") or 2), 15))
        except (TypeError, ValueError):
            days = 2
        args = {"destination": dest, "days": days,
                "start_date": body.get("start_date"),
                "interests": body.get("interests") or [],
                "budget": body.get("budget")}
        try:
            cheap = itinerary_tool.build_plan(hotel_level="经济", transport="公交", **args)
            fast = itinerary_tool.build_plan(hotel_level="舒适", transport="自驾", **args)
        except Exception as e:  # noqa: BLE001
            return self._error(500, "对比生成失败：%s: %s" % (type(e).__name__, e))

        def transit_of(plan):
            return sum(int(a.get("transit_min") or 0)
                       for d in plan.get("days") or [] for a in d.get("attractions") or [])

        def total_of(plan):
            return int((plan.get("summary") or {}).get("total_cost") or 0)

        return self._json({"ok": True, "cheap": cheap, "fast": fast, "diff": {
            "cost": total_of(fast) - total_of(cheap),
            "transit_min": transit_of(fast) - transit_of(cheap),
            "hotel": "经济 → 舒适",
        }})

    def _shared(self, token):
        row = db.get_share((token or "").strip())
        if not row:
            return self._error(404, "分享链接已失效")
        html = guide.render_html(row["plan"], readonly="只读分享 · 由 %s 分享" % row["username"])
        return self._send(200, html, "text/html; charset=utf-8")

    # ---------------- MCP over HTTP ----------------
    def _mcp(self):
        """把 MCP 的 JSON-RPC 方法暴露成 HTTP 端点。

        可以用 curl 直接体验（答辩现场演示「同一套工具，两种用法」）：
            curl -s localhost:8000/api/mcp -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
        """
        req = self._body()
        if not isinstance(req, dict):
            return self._json(protocol.err(None, protocol.PARSE_ERROR, "请求体不是合法 JSON"))
        rid = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}
        if method == "initialize":
            return self._json(protocol.ok(rid, {
                "protocolVersion": protocol.PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "zhixing-travel-agent", "version": config.APP_VERSION},
            }))
        if method == "tools/list":
            return self._json(protocol.ok(rid, {"tools": registry.list_tools()}))
        if method == "tools/call":
            name = params.get("name")
            if not name:
                return self._json(protocol.err(rid, protocol.INVALID_PARAMS, "缺少 params.name"))
            result, _ = registry.call_tool(name, params.get("arguments") or {})
            return self._json(protocol.ok(rid, result))
        if method == "ping":
            return self._json(protocol.ok(rid, {}))
        return self._json(protocol.err(rid, protocol.METHOD_NOT_FOUND, "未知方法：%s" % method))

    # ---------------- 静态文件与导出 ----------------
    def _static(self, rel):
        rel = os.path.normpath(unquote(rel)).lstrip("/\\")
        # 攻略产物在可写数据目录，URL 仍保持 /static/guides/...
        head, sep, tail = rel.partition(os.sep)
        if head == "guides" and sep:
            root = os.path.realpath(config.GUIDES_DIR)
            rel = tail
        else:
            root = os.path.realpath(config.STATIC_DIR)
        full = os.path.realpath(os.path.join(root, rel))
        # 归一化之后再判断前缀，否则 "/static/../config.py" 会通过字符串前缀检查
        if not (full == root or full.startswith(root + os.sep)) or not os.path.isfile(full):
            return self._error(404, "静态资源不存在")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            data = f.read()
        return self._send(200, data, ctype)

    def _export(self, sid):
        msgs = db.list_messages(sid)
        lines = ["# 智行 · 出行会话导出", ""]
        for m in msgs:
            who = "我" if m["role"] == "user" else "智行"
            lines.append("## %s  %s" % (who, m["created_at"]))
            lines.append("")
            lines.append(m["content"])
            if m["role"] == "assistant" and m["steps"]:
                lines.append("")
                lines.append("<details><summary>工具调用轨迹（%d 步）</summary>" % len(m["steps"]))
                lines.append("")
                for s in m["steps"]:
                    lines.append("- **%s**：%s %s" % (s.get("title"), s.get("detail") or s.get("summary") or "",
                                                     "·%sms" % s["elapsed_ms"] if s.get("elapsed_ms") else ""))
                lines.append("")
                lines.append("</details>")
            lines.append("")
        body = "\n".join(lines)
        data = body.encode("utf-8")
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", 'attachment; filename="zhixing-session-%d.md"' % sid)
            self.end_headers()
            self.wfile.write(data)
        except _GONE as exc:
            self.close_connection = True
            raise ClientGone() from exc


class Server(ThreadingHTTPServer):
    """线程版 HTTP 服务，唯一定制点：客户端断连不要当事故打出来。

    浏览器刷新、切页、关标签都会直接 RST 连接。这时读请求行/写响应都会抛
    ConnectionResetError，但它不是服务端故障——默认 handle_error 会甩一整段
    traceback，把日志淹掉，排查真问题时反倒看不见。
    """
    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ClientGone,) + _GONE):
            return
        super().handle_error(request, client_address)


def main():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    db._connect()  # noqa: SLF001  建表
    _ensure_demo_user()
    srv = Server((config.BIND, config.PORT), Handler)
    print("=" * 52)
    print(" %s  v%s" % (config.APP_NAME, config.APP_VERSION))
    print(" 地址: http://%s:%d" % ("127.0.0.1" if config.BIND == "0.0.0.0" else config.BIND, config.PORT))
    pi_ok, pi_reason = pi_bridge.available()
    print(" 引擎: %s" % ("Pi agent harness（RPC）" if pi_ok else "未就绪 —— %s" % pi_reason))
    print(" MCP 工具: %s" % ", ".join(t["name"] for t in registry.list_tools()))
    print(" 高德: %s" % ("已配置" if config.AMAP_KEY else "未配置（POI 走本地示例数据）"))
    print(" 体验账号: %s / %s" % DEMO_USER)
    print("=" * 52)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        pi_bridge.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()
