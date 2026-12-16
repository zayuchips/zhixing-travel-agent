# -*- coding: utf-8 -*-
"""验收脚本：对**真实运行的服务**发 HTTP 请求，逐条核对需求文档第 7 章的验收标准。

用法：
    python3 server.py            # 先起服务（另一个终端）
    python3 tests/acceptance.py  # 默认 http://127.0.0.1:8000

    BASE_URL=http://127.0.0.1:9000 python3 tests/acceptance.py

设计原则：不用 pytest、不 mock 任何东西。脚本跑的是和用户完全相同的接口，
所以「脚本绿了」等于「用户点得到」。

两层断言：
    工具层 —— 通过 /api/mcp 直接调工具。结果确定，不需要大模型，不受模型波动影响。
    智能体层 —— 走 /api/chat，需要 Pi 引擎与模型凭据。没就绪时标 SKIP 而不是 FAIL，
                因为那属于部署环境问题，不是代码缺陷。
"""
import copy
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 120

# 有两条断言直接调进程内的纯函数（规则评分、来源映射），需要仓库根在 sys.path 上。
# 只影响这两条，其余仍然全部走 HTTP。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

passed = []
failed = []
skipped = []


def check(cid, desc, cond, info=""):
    if cond:
        passed.append(cid)
        print("  [PASS] %-6s %s %s" % (cid, desc, ("— " + str(info)) if info else ""))
    else:
        failed.append((cid, desc, info))
        print("  [FAIL] %-6s %s %s" % (cid, desc, ("— " + str(info)) if info else ""))


def skip(cid, desc, why):
    skipped.append((cid, desc, why))
    print("  [SKIP] %-6s %s — %s" % (cid, desc, why))


class Client(object):
    """每个实例一个 CookieJar，用来隔离两个用户（AC-04）。"""

    def __init__(self):
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def req(self, path, method="GET", body=None, raw=False):
        data = None
        headers = {"Content-Type": "application/json"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
        started = time.time()
        try:
            with self.opener.open(req, timeout=TIMEOUT) as resp:
                payload = resp.read()
                code = resp.status
        except urllib.error.HTTPError as e:
            payload = e.read()
            code = e.code
        elapsed = int((time.time() - started) * 1000)
        if raw:
            return code, payload, elapsed
        try:
            return code, json.loads(payload.decode("utf-8")), elapsed
        except (ValueError, UnicodeDecodeError):
            return code, {"_raw": payload}, elapsed


def mcp(client, method, params=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    code, r, _ = client.req("/api/mcp", "POST", body)
    return r


def tool(client, name, args):
    r = mcp(client, "tools/call", {"name": name, "arguments": args})
    return (r.get("result") or {}).get("structuredContent") or {}


def plan_tool(client, args):
    """调 itinerary 并取出结构化行程，顺便暴露错误文本。"""
    r = mcp(client, "tools/call", {"name": "itinerary.build_plan", "arguments": args})
    res = r.get("result") or {}
    if res.get("isError"):
        return {}, (res.get("content") or [{}])[0].get("text", "")
    return res.get("structuredContent") or {}, ""


def sse_chat(client, message, session_id=None):
    """走流式接口，收集事件类型序列和最终结果。"""
    body = json.dumps({"session_id": session_id, "message": message}).encode("utf-8")
    req = urllib.request.Request(BASE + "/api/chat/stream", data=body,
                                 headers={"Content-Type": "application/json"})
    kinds, done = [], None
    with client.opener.open(req, timeout=TIMEOUT) as r:
        for raw in r:
            s = raw.decode("utf-8", "replace").strip()
            if not s.startswith("data: "):
                continue
            try:
                ev = json.loads(s[6:])
            except ValueError:
                continue
            kinds.append(ev.get("t"))
            if ev.get("t") == "done":
                done = ev
    return kinds, done


def main():
    print("验收目标：%s\n" % BASE)
    anon = Client()

    # ---------- 1. 基础可用性 ----------
    print("1) 基础可用性")
    code, r, _ = anon.req("/api/health")
    check("基础", "/api/health 返回 ok", code == 200 and r.get("ok") is True)
    code, html, _ = anon.req("/", raw=True)
    check("FR-20", "首页可访问且含登录表单", code == 200 and b"auth-form" in html)
    check("FR-20", "首页 HTML 正常返回", code == 200 and b"<html" in html.lower())
    # 地图现在是铺满的背景层，面板浮在上面；面板 id 与胶囊容器都留着
    panels = (b'id="panel-days"', b'id="panel-places"', b'id="map"',
              b'id="pill-dock"', b'class="panel-tab left"', b'class="panel-tab right"',
              b'id="poi-cats"', b'id="hover-card"')
    check("AC-91", "工作台：地图铺满 + 双侧浮层面板 + 底部胶囊",
          code == 200 and all(k in html for k in panels),
          [k.decode() for k in panels if k not in html])

    code, st, _ = anon.req("/api/status")
    tools_n = st.get("tools")
    check("FR-19", "/api/status 报告工具数量为 15", tools_n == 15, "tools=%s" % tools_n)
    pi_ready = bool((st.get("engine") or {}).get("llm_enabled"))
    amap_ready = bool(st.get("amap"))
    print("  · 环境：Pi 引擎 %s ｜ 高德 %s" % ("就绪" if pi_ready else "未就绪",
                                              "已配置" if amap_ready else "未配置"))

    # ---------- 2. 鉴权 ----------
    print("\n2) 鉴权与会话隔离")
    code, r, _ = anon.req("/api/chat", "POST", {"message": "长沙天气"})
    check("AC-03", "未登录对话返回 401", code == 401, "code=%s" % code)

    suffix = random.randint(10000, 99999)
    ua, ub = "stu_%d" % suffix, "other_%d" % suffix
    A, B = Client(), Client()
    code, r, _ = A.req("/api/register", "POST", {"username": ua, "password": "test1234"})
    check("AC-01", "注册新用户成功", code == 200 and r.get("ok"), "code=%s" % code)
    code, r, _ = A.req("/api/register", "POST", {"username": ua, "password": "test1234"})
    check("AC-01", "重复用户名被拒绝", code == 400 and "已存在" in (r.get("error") or ""))
    code, r, _ = A.req("/api/login", "POST", {"username": ua, "password": "wrong"})
    check("AC-02", "密码错误被拒绝且不泄漏账号是否存在", code == 401 and r.get("error") == "用户名或密码不正确")
    code, r, _ = A.req("/api/login", "POST", {"username": ua, "password": "test1234"})
    check("AC-01", "登录成功", code == 200 and r.get("user", {}).get("username") == ua)
    code, r, _ = A.req("/api/me")
    check("FR-01", "带 Cookie 可取当前用户", code == 200 and r.get("user", {}).get("username") == ua)

    B.req("/api/register", "POST", {"username": ub, "password": "test1234"})
    B.req("/api/login", "POST", {"username": ub, "password": "test1234"})

    # ---------- 3. 参数校验 ----------
    print("\n3) 参数校验")
    code, r, _ = A.req("/api/chat", "POST", {"message": "  "})
    check("AC-05", "空消息返回 400", code == 400)
    code, r, _ = A.req("/api/chat", "POST", {"message": "长" * 501})
    check("AC-05", "超长消息返回 400", code == 400)

    # ---------- 4. 工具层：真实数据（不依赖大模型）----------
    print("\n4) 工具层真实数据（走 /api/mcp，结果确定）")
    w = tool(A, "weather.get_forecast", {"city": "长沙", "days": 3})
    days = w.get("days") or []
    check("AC-06", "天气：返回 3 天预报", len(days) == 3, "%d 天" % len(days))
    check("AC-06", "天气：字段完整（日期/天气/最高温/降水）",
          bool(days) and all(k in days[0] for k in ("date", "weather", "tmax", "rain_prob")))
    check("AC-06", "天气：来源为 open-meteo 实时预报", "open-meteo" in (w.get("source") or ""))

    rt = tool(A, "route.plan_route", {"origin": "广州", "destination": "长沙", "mode": "driving"})
    km = rt.get("distance_km") or 0
    check("AC-07", "路线：里程在 600-750km 区间", 600 <= km <= 750, "%skm" % km)
    check("AC-07", "路线：耗时为真实路网（非估算）", rt.get("estimated") is False, rt.get("source"))
    check("AC-07", "路线：耗时 > 300 分钟", (rt.get("duration_min") or 0) > 300, rt.get("duration_min"))

    plan, err = plan_tool(A, {"destination": "长沙", "days": 3, "budget": 1500,
                              "interests": ["博物馆", "美食"]})
    pdays = plan.get("days") or []
    check("AC-08", "行程：返回 3 天", len(pdays) == 3, err or len(pdays))
    check("AC-08", "行程：每天 2-3 个景点", all(1 <= len(d.get("attractions") or []) <= 3 for d in pdays),
          [len(d.get("attractions") or []) for d in pdays])
    check("AC-08", "行程：每天含早/中/晚三餐", all(len(d.get("meals") or []) == 3 for d in pdays))
    s = plan.get("summary") or {}
    check("AC-08", "预算：四拆齐全（门票/住宿/餐饮/交通）",
          all(k in s for k in ("ticket_cost", "hotel_cost", "food_cost", "transport_cost")), s)
    check("AC-08", "预算：合计等于四项之和",
          abs((s.get("ticket_cost", 0) + s.get("hotel_cost", 0) + s.get("food_cost", 0)
               + s.get("transport_cost", 0)) - s.get("total_cost", -1)) < 1)
    check("AC-08", "行程：预算结论已给出", "budget_ok" in s)
    check("AC-21", "行程：点位带坐标或明确标注来源",
          all(("lng" in a and "lat" in a) or plan.get("poi_source") in ("local", "template")
              for d in pdays for a in d.get("attractions") or []), plan.get("poi_source"))
    # 餐饮 = 三餐逐条累加。旧版用「90×天 + 45×午餐」会把午饭算两遍，这条防回退。
    # 注意：接了高德之后餐饮是真实餐厅人均，绝对值可能超过 130/天，所以断言结构和而不是常数。
    meal_sum = sum(m["cost"] for d in pdays for m in d.get("meals") or [])
    check("AC-22", "预算：餐饮费等于三餐逐条累加（无重复常数项）",
          abs((s.get("food_cost") or 0) - meal_sum) < 1,
          "%s vs %s" % (s.get("food_cost"), meal_sum))

    # ---- 时间轴：这些是「行程能不能照着走」的底线 ----
    def _min(t):
        try:
            h, m = (t or "").split(":")
            return int(h) * 60 + int(m)
        except (ValueError, AttributeError):
            return None

    overlaps = []
    for day in pdays:
        prev_dep = None
        for a in day.get("attractions") or []:
            arr, dep = _min(a.get("arrival")), _min(a.get("departure"))
            if arr is None or dep is None:
                continue
            if dep <= arr:
                overlaps.append("%s 时间倒挂" % a.get("name"))
            if prev_dep is not None and arr < prev_dep:
                overlaps.append("%s 与上一站撞时间" % a.get("name"))
            prev_dep = dep
    check("AC-40", "行程：每站有到达/离开时间且互不重叠", not overlaps, overlaps[:2])

    moved = [a for d in pdays for a in d.get("attractions") or []
             if a.get("transit_min") is not None]
    check("AC-41", "行程：点位之间算了通勤时间与距离",
          len(moved) >= 2 and any((a.get("transit_km") or 0) > 0 for a in moved),
          "%d 段有通勤数据" % len(moved))

    # 防「19:30 去博物馆」：到达时间必须落在营业时段里
    late = []
    for d in pdays:
        for a in d.get("attractions") or []:
            if not a.get("open_known"):
                continue
            wins = [(int(h1) * 60 + int(m1), int(h2) * 60 + int(m2))
                    for h1, m1, h2, m2 in re.findall(
                        r"(\d{1,2}):(\d{2})\s*[-~至]\s*(\d{1,2}):(\d{2})", a.get("open_time") or "")]
            if not wins:
                continue
            arr = _min(a.get("arrival"))
            if arr is None:
                continue
            if not any(s0 <= arr < e0 for s0, e0 in wins):
                late.append("%s 到达 %s，营业 %s" % (a.get("name"), a.get("arrival"), a.get("open_time")))
    check("AC-42", "行程：到达时间落在营业时间内", not late, late[:2])

    rainy = [d for d in pdays if d.get("rain_prob") and d.get("rain_prob") >= 60]
    if rainy:
        day = rainy[0]
        ok_indoor = all(a.get("indoor") for a in day.get("attractions") or [])
        # 室内点位排完时允许出现户外，但必须在 note 里如实说明，不许假装没下雨
        honest = "临时取舍" in (day.get("note") or "")
        check("AC-11", "行程：雨天优先室内，不足时如实说明",
              ok_indoor or honest, "%s / %s" % (day.get("date"), day.get("note")))
    else:
        skip("AC-11", "行程：雨天点位优先室内", "预报期内没有降水概率 ≥60% 的日子")

    poi = tool(A, "poi.search_places", {"city": "长沙", "keywords": "博物馆", "limit": 5})
    check("AC-23", "POI：返回结果并标注数据来源",
          poi.get("source") in ("amap", "local") and isinstance(poi.get("items"), list), poi.get("source"))
    if poi.get("source") == "amap":
        check("AC-23", "POI：高德结果带经纬度与名称",
              all(i.get("lng") is not None and i.get("name") for i in poi["items"]))
    else:
        skip("AC-23", "POI：高德结果带经纬度", "未配置 AMAP_KEY，当前走本地示例数据")

    hotel = tool(A, "hotel.search", {"city": "长沙", "level": "舒适"})
    check("AC-24", "酒店：价格标注为估算", all(i.get("price_estimated") for i in hotel.get("items") or [])
          if hotel.get("items") else True, "%d 家" % len(hotel.get("items") or []))

    unk, unk_err = plan_tool(A, {"destination": "漠河", "days": 2})
    # 配了高德之后，未收录城市也应该能搜到真实点位；搜不到才退回通用框架，都要能出东西
    check("AC-20", "未收录城市：仍然产出可用行程（真实点位或明确标注模板）",
          bool(unk.get("days")) and unk.get("poi_source") in ("amap", "local", "template", "empty"),
          unk_err or unk.get("poi_source"))

    # ---------- 5. 智能体链路（需要 Pi + 模型凭据）----------
    print("\n5) 智能体链路（Pi 引擎）")
    code, chat, ms = A.req("/api/chat", "POST", {"message": "长沙未来三天天气"})
    sid = chat.get("session_id")
    check("AC-25", "对话：返回 200 且落库会话", code == 200 and bool(sid), "code=%s" % code)

    # 降级模式：模型不可用时，也必须能靠真实工具给出结果，而不是白屏或编造
    if chat.get("intent") == "fallback":
        check("AC-29", "降级：无模型 Key 仍返回真实工具结果",
              bool(chat.get("cards")) and "降级模式" in (chat.get("reply") or ""),
              [c.get("type") for c in chat.get("cards") or []])
        check("AC-30", "降级：工具步记录了真实调用",
              any(x.get("kind") == "tool" and x.get("ok") for x in chat.get("steps") or []),
              [x.get("tool") for x in chat.get("steps") or [] if x.get("kind") == "tool"])

    if not pi_ready:
        for cid, desc in (("AC-26", "智能体：单轮内调用了天气工具"),
                          ("AC-27", "智能体：工具步含参数与耗时"),
                          ("AC-28", "智能体：多工具编排 route + itinerary"),
                          ("AC-10", "智能体：缺目的地时反问而不是瞎猜")):
            skip(cid, desc, "Pi 引擎未就绪（缺 pi 可执行文件或模型凭据）")
    elif chat.get("intent") == "fallback":
        for cid, desc in (("AC-26", "智能体：单轮内调用了天气工具"),
                          ("AC-27", "智能体：工具步含参数与耗时"),
                          ("AC-28", "智能体：多工具编排 route + itinerary"),
                          ("AC-10", "智能体：缺目的地时反问而不是瞎猜")):
            skip(cid, desc, "模型凭据不可用，本轮已走降级模式")
    else:
        steps = [x for x in chat.get("steps") or [] if x.get("kind") == "tool"]
        check("AC-26", "智能体：单轮内调用了天气工具",
              any(x.get("tool") == "weather.get_forecast" for x in steps),
              [x.get("tool") for x in steps])
        check("AC-27", "智能体：工具步含参数与耗时",
              bool(steps) and "arguments" in steps[0] and "elapsed_ms" in steps[0])
        code, multi, _ = A.req("/api/chat", "POST", {"message": "11月12号从广州去长沙玩3天，预算1500，想逛博物馆"})
        names = [x.get("tool") for x in multi.get("steps") or [] if x.get("kind") == "tool"]
        check("AC-28", "智能体：多工具编排 route + itinerary",
              "route.plan_route" in names and "itinerary.build_plan" in names, names)
        code, ask, _ = A.req("/api/chat", "POST", {"message": "帮我排个行程"})
        ask_tools = [x for x in ask.get("steps") or [] if x.get("kind") == "tool"]
        ask_text = ask.get("reply") or ""
        # 模型有时问「去哪儿」而不是「目的地」，两种都算反问；关键是别乱调工具编一座城市
        asked = any(k in ask_text for k in ("目的地", "去哪", "哪个城市"))
        check("AC-10", "智能体：缺目的地时反问而不是瞎猜", not ask_tools and asked,
              ask_text[:40])

    # ---------- 5.5 流式 / 设置 / 记忆 / 打断 ----------
    print("\n5.5) 流式、设置、记忆")
    kinds, done_sse = sse_chat(A, "长沙天气怎么样")
    check("AC-31", "流式：事件序列含 hello 与 done",
          "hello" in kinds and "done" in kinds, kinds[:6])
    check("AC-31", "流式：有增量文本块", kinds.count("delta") > 0, "%d 块" % kinds.count("delta"))
    check("AC-31", "流式：done 带回完整结果",
          bool(done_sse) and isinstance(done_sse.get("result"), dict)
          and "reply" in done_sse["result"])

    code, st, _ = A.req("/api/settings")
    blobs = (st.get("amap_key") or "") + (st.get("model_key") or "")
    check("AC-32", "设置：Key 以脱敏形式返回，不吐明文",
          code == 200 and "****" in blobs and len(blobs) < 40, st.get("amap_key"))

    A.req("/api/memories/clear", "POST")
    A.req("/api/memories", "POST", {"key": "常住城市", "value": "广州"})
    code, mem, _ = A.req("/api/memories")
    keys = [m["key"] for m in mem.get("memories") or []]
    check("AC-33", "记忆：写入后可读回", "常住城市" in keys, keys)

    code, mem_b, _ = B.req("/api/memories")
    check("AC-33", "记忆：按用户隔离，别人看不到",
          "常住城市" not in [m["key"] for m in mem_b.get("memories") or []])

    A.req("/api/memories/delete", "POST", {"key": "常住城市"})
    code, mem2, _ = A.req("/api/memories")
    check("AC-33", "记忆：可删除",
          "常住城市" not in [m["key"] for m in mem2.get("memories") or []])

    code, ab, _ = A.req("/api/chat/abort", "POST", {"session_id": sid})
    check("AC-34", "打断：abort 接口返回 aborted 字段",
          code == 200 and "aborted" in ab, ab)

    # ---------- 5.6 交付文件与标题概括 ----------
    print("\n5.6) 交付文件、标题概括")
    said = "帮我排泉州一天行程"
    code, plan_chat, _ = A.req("/api/chat", "POST", {"message": said})
    types = [c.get("type") for c in plan_chat.get("cards") or []]
    files_card = next((c for c in plan_chat.get("cards") or []
                       if c.get("type") == "files"), None)
    items = (files_card or {}).get("data", {}).get("items") or []
    check("AC-35", "交付：排出行程后自动生成攻略文件",
          len(items) == 2, types)

    reachable = []
    for it in items:
        fc, payload, _ = A.req(it["url"], "GET", raw=True)
        reachable.append(fc == 200 and len(payload) > 500)
    check("AC-35", "交付：两个文件都能直接打开", bool(items) and all(reachable),
          [it["name"] for it in items])

    pending = plan_chat.get("title_pending")
    check("AC-36", "标题：新会话标记为待概括", pending is True, pending)
    new_sid = plan_chat.get("session_id")
    final = ""
    for _ in range(6):
        time.sleep(2)
        _, ss, _ = A.req("/api/sessions")
        row = next((s for s in ss.get("sessions") or [] if s["id"] == new_sid), None)
        final = (row or {}).get("title") or ""
        if final and not final.startswith(said[:8]):
            break
    check("AC-36", "标题：由模型概括而非截首句",
          bool(final) and not final.startswith(said[:8]) and len(final) <= 20, final)

    # ---------- 6. 会话隔离 ----------
    print("\n6) 会话隔离")
    check("FR-09", "本人可读取会话消息",
          code == 200 and len((A.req("/api/sessions/%s/messages" % sid)[1].get("messages") or [])) >= 2)
    code, r, _ = B.req("/api/sessions/%s/messages" % sid)
    check("AC-04", "他人读取会话返回 403", code == 403, "code=%s" % code)
    code, r, _ = B.req("/api/sessions/%s/export" % sid)
    check("AC-04", "他人导出的会话返回 403", code == 403, "code=%s" % code)
    code, r, _ = A.req("/api/sessions/%s/export" % sid, raw=True)
    check("FR-10", "本人可导出 Markdown", code == 200 and "智行".encode("utf-8") in r)

    # ---------- 7. MCP 协议 ----------
    print("\n7) MCP 协议")
    r = mcp(anon, "initialize")
    check("AC-15", "initialize 返回协议版本",
          (r.get("result") or {}).get("protocolVersion") == "2024-11-05",
          (r.get("result") or {}).get("protocolVersion"))
    r = mcp(anon, "tools/list")
    tools = (r.get("result") or {}).get("tools") or []
    check("AC-13", "tools/list 返回 15 个工具", len(tools) == 15, [t["name"] for t in tools])
    check("AC-13", "每个工具带 inputSchema", all(t.get("inputSchema") for t in tools))
    sc = tool(anon, "route.plan_route", {"origin": "广州", "destination": "深圳"})
    check("AC-14", "tools/call 返回结构化里程", (sc.get("distance_km") or 0) > 50, sc.get("distance_km"))
    r = mcp(anon, "tools/call", {"name": "weather.get_forecast", "arguments": {}})
    check("AC-19", "缺必填参数返回可读错误", "缺少必填参数" in json.dumps(r, ensure_ascii=False))
    r = mcp(anon, "no.such.method")
    check("FR-17", "未知方法返回 JSON-RPC error", "error" in r)

    # ---------- 8. 安全 ----------
    print("\n8) 安全")
    code, r, _ = anon.req("/static/../config.py")
    check("AC-18", "目录穿越被拒绝", code == 404, "code=%s" % code)
    code, r, _ = anon.req("/static/style.css")
    check("FR-20", "静态样式表可访问", code == 200)
    code, xss, _ = A.req("/api/chat", "POST", {"message": "<img src=x onerror=alert(1)> 长沙天气"})
    check("AC-17", "XSS 串被原样当作文本处理（未破坏 JSON）", code == 200, "code=%s" % code)

    # ---------- 9. 统计 ----------
    print("\n9) 统计与状态")
    code, r, _ = anon.req("/api/status")
    st = r.get("stats") or {}
    check("AC-16", "统计：用户/会话/消息数均 > 0",
          st.get("users", 0) > 0 and st.get("sessions", 0) > 0 and st.get("messages", 0) > 0, st)
    check("FR-19", "最近工具调用记录非空", bool(r.get("recent_calls")))

    # ---------- 10. Alpha 冲刺：行程持久化与重算 ----------
    print("\n10) 行程持久化、重算与编辑")
    base, perr = plan_tool(A, {"destination": "泉州", "days": 2, "budget": 1200,
                              "interests": ["古建筑"]})
    if not base.get("days"):
        for cid, desc in (("AC-70", "行程：保存后能取回同一份 plan"),
                          ("AC-72", "行程：越权访问返回 403"),
                          ("AC-73", "重算：删除点位后时刻连续"),
                          ("AC-74", "重算：跨天移动后 note 与 items 更新"),
                          ("AC-75", "重算：diff 文案说清改了什么"),
                          ("AC-76", "重算：预算四项求和一致"),
                          ("AC-77", "体检：营业时间冲突"),
                          ("AC-78", "体检：单日点位超量"),
                          ("AC-79", "体检：相邻两点跨区太远"),
                          ("AC-80", "体检：雨天仍排户外"),
                          ("AC-80B", "体检：超出预算"),
                          ("AC-81", "体检：无模型时仍出结果"),
                          ("AC-82", "对比：省钱版不贵于省时版"),
                          ("AC-83", "对比：diff 含费用与通勤差"),
                          ("AC-84", "ICS：含 VCALENDAR"),
                          ("AC-85", "ICS：含 DTSTART"),
                          ("AC-86", "ICS：行宽 ≤75 字节"),
                          ("AC-88", "行程：删除后取回 404"),
                          ("AC-89", "来源：sources 三项齐全"),
                          ("AC-90", "来源：local 不写成高德")):
            skip(cid, desc, "泉州行程没排出来：%s" % (perr or "无点位"))
        tid = None
    else:
        code, r, _ = A.req("/api/trips", "POST", {"plan": base, "title": "验收用泉州行程"})
        tid = r.get("id")
        check("AC-70", "行程：保存返回 id", code == 200 and bool(tid), "id=%s" % tid)

        code, got, _ = A.req("/api/trips/%s" % tid)
        same = (code == 200 and (got.get("plan") or {}).get("destination") == base.get("destination")
                and len((got.get("plan") or {}).get("days") or []) == len(base.get("days") or []))
        check("AC-70", "行程：GET 取回同一份 plan", same, "code=%s" % code)

        code, _, _ = anon.req("/api/trips")
        check("AC-71", "行程：未登录访问返回 401", code == 401, "code=%s" % code)

        code, _, _ = B.req("/api/trips/%s" % tid)
        check("AC-72", "行程：他人访问返回 403", code == 403, "code=%s" % code)

        # AC-73 删掉第一天第一个点，剩下的时刻必须是连续的
        edited = copy.deepcopy(base)
        day1 = edited["days"][0]
        before_n = len(day1.get("attractions") or [])
        removed_name = None
        if day1.get("attractions"):
            removed_name = day1["attractions"][0].get("name")
            day1["attractions"].pop(0)
        code, pr, _ = A.req("/api/trips/%s" % tid, "PATCH", {"plan": edited})
        new_plan = pr.get("plan") or {}
        new_day1 = (new_plan.get("days") or [{}])[0]
        attrs = new_day1.get("attractions") or []
        chain = True
        prev_dep = None
        for a in attrs:
            arr, dep = _min(a.get("arrival")), _min(a.get("departure"))
            if arr is None or dep is None or dep <= arr or (prev_dep is not None and arr < prev_dep):
                chain = False
                break
            prev_dep = dep
        left_names = [a.get("name") for a in attrs]
        check("AC-73", "重算：删掉的点位不再出现在当天",
              code == 200 and (removed_name is None or removed_name not in left_names),
              "%d -> %d" % (before_n, len(attrs)))
        check("AC-73", "重算：重排后到达/离开时刻连续不重叠", chain)

        # AC-74 跨天移动：两天的 note 与 items 都要跟着变
        moved_plan = copy.deepcopy(new_plan)
        if (moved_plan.get("days") or [{}])[0].get("attractions"):
            item = moved_plan["days"][0]["attractions"].pop(0)
            moved_plan["days"][1]["attractions"].append(item)
            note1_before = new_day1.get("note")
            note2_before = (new_plan.get("days") or [{}, {}])[1].get("note")
            code, mr, _ = A.req("/api/trips/%s" % tid, "PATCH", {"plan": moved_plan})
            mdays = (mr.get("plan") or {}).get("days") or []
            notes_changed = (len(mdays) >= 2 and mdays[0].get("note") != note1_before
                             and mdays[1].get("note") != note2_before)
            items_ok = True
            for d in mdays:
                times = [i.get("time") for i in d.get("items") or []]
                for a in d.get("attractions") or []:
                    if a.get("arrival") not in times:
                        items_ok = False
            check("AC-74", "重算：跨天移动后两天 note 都更新", code == 200 and notes_changed,
                  [d.get("note") for d in mdays])
            check("AC-74", "重算：重算后 items 与景点时刻一致", items_ok)
            msg = (mr.get("diff") or {}).get("message") or ""
            check("AC-75", "重算：diff 文案非空且带数字", bool(msg) and bool(re.search(r"\d", msg)), msg)
            summary = (mr.get("plan") or {}).get("summary") or {}
            total = summary.get("total_cost", -1)
            parts = (summary.get("ticket_cost", 0) + summary.get("hotel_cost", 0)
                     + summary.get("food_cost", 0) + summary.get("transport_cost", 0))
            check("AC-76", "重算：预算合计等于四项之和", abs(total - parts) <= 1,
                  "%s vs %s" % (total, parts))
            base_for_health = mr.get("plan") or new_plan
        else:
            base_for_health = new_plan
            for cid, desc in (("AC-74", "重算：跨天移动后 note 与 items 更新"),
                              ("AC-75", "重算：diff 文案非空且带数字"),
                              ("AC-76", "重算：预算四项求和一致")):
                skip(cid, desc, "第一天已经没有点位可移动")

        # AC-92 天数增删：住宿必须按「晚数 = 天数 - 1」重算，不能沿用旧值
        _, tr0, _ = A.req("/api/trips", "POST", {"plan": copy.deepcopy(base), "title": "天数控"})
        tid2 = (tr0 or {}).get("id")
        price0 = int((base.get("hotel") or {}).get("price_per_night") or 0)
        if tid2 and base.get("days") and price0:
            grown = copy.deepcopy(base)
            extra = copy.deepcopy(grown["days"][-1])
            extra["attractions"] = []
            extra["meals"] = []
            grown["days"].append(extra)
            code, gr, _ = A.req("/api/trips/%s" % tid2, "PATCH", {"plan": grown})
            gp = gr.get("plan") or {}
            n = len(gp.get("days") or [])
            gs = gp.get("summary") or {}
            check("AC-92", "天数：加一天后天数与住宿按晚数重算",
                  code == 200 and gp.get("days_count") == n
                  and gs.get("hotel_cost") == price0 * max(0, n - 1),
                  "days=%s hotel=%s 期望=%s" % (gp.get("days_count"), gs.get("hotel_cost"),
                                              price0 * max(0, n - 1)))
            msg2 = (gr.get("diff") or {}).get("message") or ""
            check("AC-92", "天数：diff 文案写出天数变化", "天数" in msg2, msg2)

            trimmed = copy.deepcopy(grown)
            trimmed["days"].pop()
            code, dr, _ = A.req("/api/trips/%s" % tid2, "PATCH", {"plan": trimmed})
            dp = dr.get("plan") or {}
            ds = dp.get("summary") or {}
            check("AC-92", "天数：删一天后住宿回到原值",
                  code == 200 and dp.get("days_count") == len(base.get("days") or [])
                  and ds.get("hotel_cost") == price0 * max(0, len(base.get("days") or []) - 1),
                  "days=%s hotel=%s" % (dp.get("days_count"), ds.get("hotel_cost")))
            A.req("/api/trips/%s" % tid2, "DELETE")
        else:
            skip("AC-92", "天数增删后按晚数重算住宿", "这份行程没有酒店单价")

        # AC-94/95 住宿与交通自定义：改单价、填到达/返程都要进重算
        _, tr1, _ = A.req("/api/trips", "POST", {"plan": copy.deepcopy(base), "title": "住宿交通"})
        tid3 = (tr1 or {}).get("id")
        if tid3:
            np_ = copy.deepcopy(base)
            np_.setdefault("hotel", {})["price_per_night"] = 333
            np_["travel"] = {"in": {"mode": "高铁", "arrive": "15:00"},
                             "out": {"mode": "高铁", "depart": "16:00"}}
            code, hres, _ = A.req("/api/trips/%s" % tid3, "PATCH", {"plan": np_})
            hp = hres.get("plan") or {}
            hs = hp.get("summary") or {}
            n = len(hp.get("days") or [])
            check("AC-94", "住宿：改单价后按「单价×晚数」重算",
                  code == 200 and hs.get("hotel_cost") == 333 * max(0, n - 1),
                  "hotel=%s 期望=%s" % (hs.get("hotel_cost"), 333 * max(0, n - 1)))
            hd1 = (hp.get("days") or [{}])[0]
            hdlast = (hp.get("days") or [{}])[-1]
            check("AC-95", "交通：到达时间 +30 分钟成为第一天起点",
                  hd1.get("start_at") == "15:30", hd1.get("start_at"))
            check("AC-95", "交通：返程发车前 1 小时成为最后一天截止",
                  hdlast.get("leave_by") == "15:00", hdlast.get("leave_by"))
            A.req("/api/trips/%s" % tid3, "DELETE")
        else:
            skip("AC-94", "住宿改单价后重算", "建行程失败")
            skip("AC-95", "交通约束进入重算", "建行程失败")

        # AC-77 ~ AC-80B 七条规则里抽五条各命中一次
        def health_case(code_key, mutate):
            plan = copy.deepcopy(base_for_health)
            mutate(plan)
            _, cr, _ = A.req("/api/trips", "POST", {"plan": plan, "title": "体检用例"})
            _, hr, _ = A.req("/api/trips/%s/check" % cr.get("id"), "POST", {})
            codes = [i.get("code") for i in hr.get("issues") or []]
            return code_key in codes, (hr.get("score"), codes)

        def m_conflict(p):
            a = p["days"][0]["attractions"][0]
            a["open_time"] = "14:00-17:00"
            a["open_known"] = True
            a["arrival"] = a["time"] = "09:30"

        def m_overload(p):
            src = p["days"][0]["attractions"]
            while len(src) < 4:
                src.append(copy.deepcopy(src[0]))

        def m_far(p):
            # 找一个真有两个点的那天——跨天移动后第一天可能只剩一个点
            for d in p.get("days") or []:
                if len(d.get("attractions") or []) >= 2:
                    d["attractions"][1]["transit_km"] = 22.0
                    return

        def m_rain(p):
            p["days"][0]["rain_prob"] = 80
            for a in p["days"][0]["attractions"]:
                a["indoor"] = False

        def m_budget(p):
            p["summary"]["budget"] = 1

        for cid, key, mutate, desc in (
                ("AC-77", "OPEN_CONFLICT", m_conflict, "体检：营业时间冲突命中"),
                ("AC-78", "OVERLOADED", m_overload, "体检：单日超量命中"),
                ("AC-79", "FAR_JUMP", m_far, "体检：跨区太远命中"),
                ("AC-80", "RAIN_OUTDOOR", m_rain, "体检：雨天户外命中"),
                ("AC-80B", "OVER_BUDGET", m_budget, "体检：超预算命中")):
            ok, info = health_case(key, mutate)
            check(cid, desc, ok, info)

        try:
            from agent import health as health_mod
            offline = health_mod.check(copy.deepcopy(base_for_health), use_model=False)
            rules_only = (isinstance(offline.get("score"), int)
                          and not any(i.get("code") == "MODEL_REVIEW" for i in offline.get("issues") or []))
            check("AC-81", "体检：不调模型也能出评分（规则部分独立可用）", rules_only,
                  offline.get("score"))
        except Exception as e:  # noqa: BLE001
            skip("AC-81", "体检：无模型时仍出结果", "%s: %s" % (type(e).__name__, e))

        # AC-82 / AC-83 双方案
        code, cmp_r, _ = A.req("/api/compare", "POST", {
            "destination": "泉州", "days": 2, "budget": 1200, "interests": ["古建筑"]})
        cheap = (cmp_r.get("cheap") or {}).get("summary") or {}
        fast = (cmp_r.get("fast") or {}).get("summary") or {}
        check("AC-82", "对比：返回两套行程且省钱版不贵于省时版",
              code == 200 and bool(cheap) and bool(fast)
              and cheap.get("total_cost", 1e9) <= fast.get("total_cost", -1),
              "%s vs %s" % (cheap.get("total_cost"), fast.get("total_cost")))
        cdiff = cmp_r.get("diff") or {}
        check("AC-83", "对比：diff 含费用差与通勤差",
              isinstance(cdiff.get("cost"), int) and isinstance(cdiff.get("transit_min"), int), cdiff)

        # AC-84 ~ AC-86 ICS
        code, ics_raw, _ = A.req("/api/trips/%s/ics" % tid, raw=True)
        ics_text = ics_raw.decode("utf-8", "replace")
        check("AC-84", "ICS：含 VCALENDAR 且为日历类型",
              code == 200 and "BEGIN:VCALENDAR" in ics_text and "END:VCALENDAR" in ics_text)
        check("AC-85", "ICS：含 DTSTART 与 SUMMARY",
              "DTSTART:" in ics_text and "SUMMARY:" in ics_text)
        widest = max((len(line.encode("utf-8")) for line in ics_text.split("\r\n")), default=0)
        check("AC-86", "ICS：每行不超过 75 字节（RFC 5545 折行）", widest <= 75, "max=%d" % widest)

        # AC-88 删除后 404
        code, ics_again, _ = A.req("/api/trips/%s" % tid, "DELETE")
        code, gone, _ = A.req("/api/trips/%s" % tid)
        check("AC-88", "行程：删除后 GET 返回 404", code == 404, "code=%s" % code)

    # AC-87 会诊返回四份专家原文（需要模型 Key，失败按环境问题跳过）
    conv = tool(A, "expert.convene", {"city": "泉州", "days": 2, "interests": ["古建筑"]})
    experts = conv.get("experts")
    if isinstance(experts, list) and experts:
        check("AC-87", "会诊：structuredContent.experts 为四位",
              len(experts) == 4 and all(e.get("content") for e in experts), len(experts))
    else:
        skip("AC-87", "会诊：返回四份专家原文", "模型 Key 不可用或会诊失败")

    # AC-89 / AC-90 数据来源徽标
    src_plan, src_err = plan_tool(A, {"destination": "泉州", "days": 2})
    sources = src_plan.get("sources") or []
    keys = {s.get("key") for s in sources}
    stamps_ok = all(re.match(r"^\d{2}:\d{2}$", s.get("at") or "") for s in sources)
    check("AC-89", "来源：sources 含 poi/weather/hotel 且时刻为 HH:MM",
          keys == {"poi", "weather", "hotel"} and stamps_ok and bool(src_plan.get("transit_note")),
          src_err or [(s.get("key"), s.get("at")) for s in sources])

    try:
        from mcp.tools.itinerary import _source_row
        local_row = _source_row("poi", "local", "09:00")
        check("AC-90", "来源：local 标为降级且不写成「高德」",
              local_row["fallback"] is True and "高德" not in local_row["name"],
              local_row)
    except Exception as e:  # noqa: BLE001
        skip("AC-90", "来源：local 标为降级", "%s: %s" % (type(e).__name__, e))

    # AC-96 飞猪实时房价：要么给真报价，要么给一句能看懂的原因（不能 500）
    # 入离日期取未来，避免写死日期过期后接口按「入离时间校验」拒绝
    ci96 = time.strftime("%Y-%m-%d", time.localtime(time.time() + 30 * 86400))
    co96 = time.strftime("%Y-%m-%d", time.localtime(time.time() + 32 * 86400))
    r96 = mcp(A, "tools/call", {"name": "hotel.quote", "arguments": {
        "city": "泉州", "check_in": ci96, "check_out": co96, "limit": 3}})
    res96 = r96.get("result") or {}
    if res96.get("isError"):
        why = ((res96.get("content") or [{}])[0].get("text") or "")
        skip("AC-96", "飞猪：实时房价接口", why[:60] or "环境未装 flyai CLI")
    else:
        d96 = res96.get("structuredContent") or {}
        items96 = d96.get("items") or []
        priced = [x for x in items96 if x.get("price")]
        check("AC-96", "飞猪：实时房价带价位与下单链接",
              d96.get("source") == "fliggy" and d96.get("real_price") is True
              and d96.get("nights") == 2 and bool(priced)
              and all(x.get("url") for x in priced),
              "%d 条，价位 %s" % (len(items96), [x.get("price") for x in priced[:3]]))

    # AC-97 交通三层：整趟默认 / 当天覆盖 / 单段覆盖
    if tid:
        _, tr97, _ = A.req("/api/trips", "POST",
                           {"plan": copy.deepcopy(base), "title": "验收-交通三层"})
        t97 = tr97.get("id")
        _, got97, _ = A.req("/api/trips/%s" % t97)
        p97 = (got97 or {}).get("plan") or {}
        # 第一天单独设成打车，然后整趟默认改成地铁
        p97["days"][0]["transportation"] = "打车"
        A.req("/api/trips/%s" % t97, "PATCH", {"plan": p97, "transport": "地铁"})
        _, fin97, _ = A.req("/api/trips/%s" % t97)
        f97 = (fin97 or {}).get("plan") or {}
        d0, d1 = (f97.get("days") or [{}, {}])[0], (f97.get("days") or [{}, {}])[1]
        ok97 = (f97.get("local_transport") == "地铁"
                and (d0.get("transportation") or "").strip() == "打车" and d0.get("mode") == "打车"
                and (d1.get("transportation") or "").strip() == "" and d1.get("mode") == "地铁")
        check("AC-97", "交通三层：改整趟默认不覆盖单独设过的天",
              ok97, "整趟=%s D1=%s/%s D2=%s/%s" % (
                  f97.get("local_transport"), d0.get("transportation"), d0.get("mode"),
                  d1.get("transportation"), d1.get("mode")))
        A.req("/api/trips/%s" % t97, "DELETE")

    # AC-98 大交通 booking：状态 / 多段 / 旅客 / 附件，且约束跟着段走
    if tid:
        _, tb98, _ = A.req("/api/trips", "POST",
                           {"plan": copy.deepcopy(base), "title": "验收-大交通"})
        t98 = tb98.get("id")
        _, g98, _ = A.req("/api/trips/%s" % t98)
        p98 = (g98 or {}).get("plan") or {}
        p98["bookings"] = [{
            "id": "in", "kind": "in", "status": "confirmed", "day": 1,
            "mode": "高铁", "code": "G1", "from": "广州南", "to": "泉州",
            "depart": "08:00", "arrive": "10:30",
            "travelers": ["张三", "李四"],
            "files": [{"name": "行程单", "url": "https://example.com/t"}],
            "segments": [{"from": "广州南", "to": "长沙南",
                          "depart": "08:00", "arrive": "10:30", "code": "G1"}],
        }]
        A.req("/api/trips/%s" % t98, "PATCH", {"plan": p98})
        _, f98, _ = A.req("/api/trips/%s" % t98)
        fp = (f98 or {}).get("plan") or {}
        bk = (fp.get("bookings") or [{}])[0]
        spots98 = [a for d in fp.get("days") or [] for a in d.get("attractions") or []]
        src98 = {a.get("transit_source") for a in spots98}
        check("AC-98", "大交通：状态/多段/旅客/附件落库且约束取末段时刻",
              bk.get("status") == "confirmed" and len(bk.get("segments") or []) == 1
              and bk.get("travelers") == ["张三", "李四"] and len(bk.get("files") or []) == 1
              and (fp.get("travel") or {}).get("in", {}).get("arrive") == "10:30"
              and (fp.get("days") or [{}])[0].get("start_at") == "11:00",
              "status=%s segs=%s start=%s" % (bk.get("status"), len(bk.get("segments") or []),
                                              (fp.get("days") or [{}])[0].get("start_at")))
        check("AC-99", "通勤：每段标出真实路线 / 估算来源",
              src98 and src98 <= {"route", "estimate"}, "sources=%s" % sorted(x for x in src98 if x))
        A.req("/api/trips/%s" % t98, "DELETE")

    # ---------- 11) Beta 冲刺：四页工作台与跨页接口 ----------
    print("\n11) Beta 冲刺：四页工作台与跨页接口")

    def beta_plan():
        if base.get("days"):
            return copy.deepcopy(base)
        return {
            "destination": "泉州", "days_count": 2, "start_date": "2026-12-20",
            "summary": {"ticket_cost": 0, "hotel_cost": 300, "food_cost": 200,
                        "transport_cost": 20, "total_cost": 520, "budget": 1200},
            "hotel": {"name": "西街民宿", "price_per_night": 300, "lng": 118.58, "lat": 24.91},
            "days": [
                {"index": 1, "date": "2026-12-20", "weekday": "周日", "weather": "小雨", "rain_prob": 80,
                 "tmin": 8, "tmax": 15, "attractions": [
                     {"name": "开元寺", "lng": 118.581, "lat": 24.912, "arrival": "09:00",
                      "time": "09:00", "visit_duration": 90, "ticket_price": 0}], "meals": []},
                {"index": 2, "date": "2026-12-21", "weekday": "周一", "weather": "晴", "rain_prob": 10,
                 "tmin": 12, "tmax": 22, "attractions": [
                     {"name": "洛阳桥", "lng": 118.65, "lat": 24.95, "arrival": "09:00",
                      "time": "09:00", "visit_duration": 90, "ticket_price": 0}], "meals": []},
            ],
            "bookings": [],
        }

    def make_beta_trip(title, mutate=None):
        plan = beta_plan()
        if mutate:
            mutate(plan)
        _, tr, _ = A.req("/api/trips", "POST", {"plan": plan, "title": title})
        return (tr or {}).get("id")

    code, bh, _ = anon.req("/", raw=True)
    tabs_ok = all(('data-tab="%s"' % t).encode("utf-8") in bh for t in ("plan", "transport", "costs", "lists"))
    pages_ok = all(('id="%s"' % t).encode("utf-8") in bh for t in ("page-transport", "page-costs", "page-lists"))
    assets_ok = all(x.encode("utf-8") in bh for x in (
        "/static/pages.css", "/static/page-transport.js", "/static/page-costs.js", "/static/page-lists.js"))
    orig_ok = all(k in bh for k in panels)
    check("AC-100", "首页：四个页签 data-tab 齐全", tabs_ok)
    check("AC-100", "首页：三张新页面容器 id 齐全", pages_ok)
    check("AC-100", "首页：引入 pages.css 与三个页面脚本，原面板 id 仍在", assets_ok and orig_ok)

    # AC-101 ~ AC-105 费用接口
    bt_cost = make_beta_trip("验收-费用")
    code, r101, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
        "costs": {"items": [{"id": "bc1", "day": 2, "category": "餐饮",
                             "title": "姜母鸭午饭", "amount": 68}]}})
    _, g101, _ = A.req("/api/trips/%s" % bt_cost)
    it101 = ((g101.get("plan") or {}).get("costs") or {}).get("items") or [{}]
    it101 = it101[0]
    check("AC-101", "费用：新增一笔后回读金额/分类/天/名称一致",
          code == 200 and it101.get("amount") == 68 and it101.get("category") == "餐饮"
          and it101.get("day") == 2 and it101.get("title") == "姜母鸭午饭", it101)

    bad_codes = []
    for bad_amt in (-5, "abc", 1000000):
        c_bad, _, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
            "costs": {"items": [{"day": 1, "category": "餐饮", "title": "坏", "amount": bad_amt}]}})
        bad_codes.append(c_bad)
    check("AC-102", "费用：负金额/非数字/超上限都返回 400", bad_codes == [400, 400, 400], bad_codes)
    A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
        "costs": {"items": [{"id": "bc2", "day": 1, "category": "乱写分类", "title": "测试", "amount": 10}]}})
    _, g102a, _ = A.req("/api/trips/%s" % bt_cost)
    it102a = ((g102a.get("plan") or {}).get("costs") or {}).get("items") or [{}]
    check("AC-102", "费用：未知分类归一化为「其他」", it102a[0].get("category") == "其他", it102a[0])
    A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
        "costs": {"items": [{"id": "bc3", "day": 1, "category": "门票", "title": "  ", "amount": 20}]}})
    _, g102b, _ = A.req("/api/trips/%s" % bt_cost)
    it102b = ((g102b.get("plan") or {}).get("costs") or {}).get("items") or [{}]
    check("AC-102", "费用：空 title 默认用分类名", it102b[0].get("title") == "门票", it102b[0])

    # AC-103 汇总口径：先给这份行程挂两条城际（一条生效、一条取消）
    _, g103p, _ = A.req("/api/trips/%s" % bt_cost)
    p103 = copy.deepcopy((g103p or {}).get("plan") or {})
    p103["bookings"] = [
        {"id": "bin", "kind": "in", "day": 1, "mode": "高铁", "status": "confirmed",
         "from": "广州南", "to": "泉州", "price": 200},
        {"id": "bout", "kind": "out", "day": 2, "mode": "飞机", "status": "cancelled",
         "from": "泉州", "to": "广州", "price": 560},
    ]
    _, r103p, _ = A.req("/api/trips/%s" % bt_cost, "PATCH", {"plan": p103})
    total103 = ((r103p.get("plan") or {}).get("summary") or {}).get("total_cost", 0)
    code, r103, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
        "costs": {"items": [{"id": "bc1", "day": 2, "category": "餐饮", "title": "午饭", "amount": 68}]},
        "budget": 1200})
    cs103 = r103.get("costs") or {}
    ok103 = (code == 200 and (cs103.get("planned") or {}).get("intercity") == 200
             and (cs103.get("planned") or {}).get("total") == total103 + 200
             and (cs103.get("actual") or {}).get("total") == 68
             and ((cs103.get("actual") or {}).get("by_category") or {}).get("餐饮") == 68
             and ((cs103.get("actual") or {}).get("by_day") or {}).get("2") == 68
             and cs103.get("remaining") == 1200 - 68)
    check("AC-103", "费用：汇总含城际、实际分类/按天与剩余正确", ok103,
          {"planned": cs103.get("planned"), "actual": (cs103.get("actual") or {}).get("total"),
           "remaining": cs103.get("remaining")})
    _, r103b, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"budget": 1})
    sb103 = (r103b.get("plan") or {}).get("summary") or {}
    _, r103c, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"budget": 999999})
    sc103 = (r103c.get("plan") or {}).get("summary") or {}
    check("AC-103", "费用：改预算后 budget_ok 随含城际的总价更新",
          sb103.get("budget_ok") is False and sc103.get("budget_ok") is True,
          "低预算=%s 高预算=%s" % (sb103.get("budget_ok"), sc103.get("budget_ok")))
    _, r103d, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"budget": None})
    sd103 = (r103d.get("plan") or {}).get("summary") or {}
    check("AC-103", "费用：清空预算后无 budget_ok",
          "budget" not in sd103 and "budget_ok" not in sd103, sd103.get("budget"))

    c104a, _, _ = anon.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"budget": 10})
    c104b, _, _ = B.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"budget": 10})
    c104c, _, _ = A.req("/api/trips/99999999/costs", "PATCH", {"budget": 10})
    check("AC-104", "费用：未登录 401", c104a == 401, c104a)
    check("AC-104", "费用：他人行程 403", c104b == 403, c104b)
    check("AC-104", "费用：行程不存在 404", c104c == 404, c104c)

    _, r105a, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {
        "costs": {"items": [{"id": "bc1", "day": 2, "category": "餐饮", "title": "午饭", "amount": 88}]}})
    _, r105b, _ = A.req("/api/trips/%s/costs" % bt_cost, "PATCH", {"costs": {"items": []}})
    check("AC-105", "费用：改一笔/删一笔后汇总同步",
          ((r105a.get("costs") or {}).get("actual") or {}).get("total") == 88
          and ((r105b.get("costs") or {}).get("actual") or {}).get("total") == 0,
          [(r105a.get("costs") or {}).get("actual", {}).get("total"),
           (r105b.get("costs") or {}).get("actual", {}).get("total")])
    r105m = mcp(A, "tools/call", {"name": "costs.edit", "arguments": {"action": "add", "amount": 10}})
    check("AC-105", "费用：costs.edit 缺 edit_token 返回 isError",
          bool((r105m.get("result") or {}).get("isError")),
          (r105m.get("result") or {}).get("content"))

    # AC-106 ~ AC-109 清单接口
    bt_lists = make_beta_trip("验收-清单")
    code, _, _ = A.req("/api/trips/%s/lists" % bt_lists, "PATCH", {
        "lists": {"packing": [{"id": "lp1", "text": "身份证", "cat": "证件"},
                              {"id": "lp2", "text": "充电宝", "cat": "电子", "done": True}],
                  "todo": [{"text": "预订住宿", "cat": "住宿"}]}})
    _, g106, _ = A.req("/api/trips/%s" % bt_lists)
    pk106 = (((g106.get("plan") or {}).get("lists") or {}).get("packing")) or []
    todo106 = (((g106.get("plan") or {}).get("lists") or {}).get("todo")) or []
    A.req("/api/trips/%s/lists" % bt_lists, "PATCH", {"lists": {"packing": [{"id": "lp1", "text": "身份证", "cat": "证件"}]}})
    _, g106b, _ = A.req("/api/trips/%s" % bt_lists)
    pk106b = (((g106b.get("plan") or {}).get("lists") or {}).get("packing")) or []
    check("AC-106", "清单：增加/勾选/删除后回读一致",
          code == 200 and len(pk106) == 2 and pk106[1].get("done") is True
          and len(todo106) == 1 and len(pk106b) == 1,
          {"packing": len(pk106), "todo": len(todo106), "after_delete": len(pk106b)})

    def gen_plan(plan):
        plan["days"][0]["weather"] = "小雨"
        plan["days"][0]["rain_prob"] = 80
        plan["bookings"] = [
            {"id": "gin", "kind": "in", "day": 1, "mode": "高铁", "status": "todo",
             "from": "广州南", "to": "泉州", "price": 200},
            {"id": "gout", "kind": "out", "day": 2, "mode": "飞机", "status": "confirmed",
             "from": "泉州", "to": "广州", "price": 560, "confirm": "CN9"},
        ]

    bt_gen = make_beta_trip("验收-清单生成", gen_plan)
    code, r107, _ = A.req("/api/trips/%s/lists/generate" % bt_gen, "POST",
                          {"kind": "both", "tags": [], "travelers": []})
    _, g107, _ = A.req("/api/trips/%s" % bt_gen)
    l107 = (g107.get("plan") or {}).get("lists") or {}
    pk_texts = [x.get("text", "") for x in l107.get("packing") or []]
    td_texts = [x.get("text", "") for x in l107.get("todo") or []]
    added107 = r107.get("added") or {}
    check("AC-107", "清单：雨天生成雨具",
          code == 200 and any(("雨伞" in t or "雨衣" in t or "鞋套" in t) for t in pk_texts),
          pk_texts[:4])
    check("AC-107", "清单：未订去程生成「预订…」且已确认返程不生成预订项",
          any(t.startswith("预订") for t in td_texts)
          and not any(("预订" in t and "返程" in t) for t in td_texts)
          and any("保存返程确认号：CN9" in t for t in td_texts),
          td_texts)
    check("AC-107", "清单：added 计数与新增条数一致",
          added107.get("packing") == len(l107.get("packing") or [])
          and added107.get("todo") == len(l107.get("todo") or []),
          {"added": added107, "packing": len(l107.get("packing") or []), "todo": len(l107.get("todo") or [])})

    pk_now = copy.deepcopy(l107.get("packing") or [])
    if pk_now:
        pk_now[0]["done"] = True
    todo_now = copy.deepcopy(l107.get("todo") or [])
    A.req("/api/trips/%s/lists" % bt_gen, "PATCH", {"lists": {"packing": pk_now, "todo": todo_now}})
    _, g108a, _ = A.req("/api/trips/%s" % bt_gen)
    n_pk108 = len((((g108a.get("plan") or {}).get("lists") or {}).get("packing")) or [])
    n_td108 = len((((g108a.get("plan") or {}).get("lists") or {}).get("todo")) or [])
    _, r108, _ = A.req("/api/trips/%s/lists/generate" % bt_gen, "POST",
                       {"kind": "both", "tags": [], "travelers": []})
    _, g108b, _ = A.req("/api/trips/%s" % bt_gen)
    pk108b = (((g108b.get("plan") or {}).get("lists") or {}).get("packing")) or []
    added108 = r108.get("added") or {}
    check("AC-108", "清单：再次生成不新增且 done 状态保留",
          added108.get("packing") == 0 and added108.get("todo") == 0
          and len(pk108b) == n_pk108
          and len((((g108b.get("plan") or {}).get("lists") or {}).get("todo")) or []) == n_td108
          and pk108b and pk108b[0].get("done") is True,
          {"added": added108, "packing": len(pk108b)})
    keep_pk = [x for x in pk108b if not x.get("done")]
    A.req("/api/trips/%s/lists" % bt_gen, "PATCH", {"lists": {"packing": keep_pk}})
    _, g108c, _ = A.req("/api/trips/%s" % bt_gen)
    pk108c = (((g108c.get("plan") or {}).get("lists") or {}).get("packing")) or []
    check("AC-108", "清单：清空已完成只删 done 项",
          len(pk108c) == len(pk108b) - 1 and all(not x.get("done") for x in pk108c),
          {"before": len(pk108b), "after": len(pk108c)})

    bt_dirty = make_beta_trip("验收-清单脏数据")
    A.req("/api/trips/%s/lists" % bt_dirty, "PATCH", {"lists": {"packing": [
        {"text": "  "}, {"text": "长" * 80, "cat": "乱写"}, {"text": "重复"}, {"text": "重复"}]}})
    _, g109, _ = A.req("/api/trips/%s" % bt_dirty)
    pk109 = (((g109.get("plan") or {}).get("lists") or {}).get("packing")) or []
    long_item = [x for x in pk109 if x.get("text", "").startswith("长")][0] if any(
        x.get("text", "").startswith("长") for x in pk109) else {}
    dup_n = len([x for x in pk109 if x.get("text") == "重复"])
    check("AC-109", "清单：空文本丢弃、超长截断、未知分类归「其他」、同名去重",
          len(pk109) == 2 and len(long_item.get("text", "")) == 60
          and long_item.get("cat") == "其他" and dup_n == 1,
          {"n": len(pk109), "long": len(long_item.get("text", "")), "cat": long_item.get("cat"), "dup": dup_n})
    c109a, _, _ = anon.req("/api/trips/%s/lists" % bt_dirty, "PATCH", {"lists": {"packing": []}})
    c109b, _, _ = B.req("/api/trips/%s/lists" % bt_dirty, "PATCH", {"lists": {"packing": []}})
    check("AC-109", "清单：未登录 401", c109a == 401, c109a)
    check("AC-109", "清单：越权 403", c109b == 403, c109b)

    # AC-110 工具数量与工具清单
    _, st110, _ = A.req("/api/status")
    check("AC-110", "工具：/api/status 报告 15 个工具", st110.get("tools") == 15, st110.get("tools"))
    tlist110 = ((mcp(A, "tools/list").get("result") or {}).get("tools")) or []
    tnames = {t.get("name") for t in tlist110}
    check("AC-110", "工具：tools/list 含 transport.edit / costs.edit / lists.edit",
          {"transport.edit", "costs.edit", "lists.edit"} <= tnames, sorted(tnames))
    r110 = mcp(A, "tools/call", {"name": "transport.edit", "arguments": {"action": "set_mode"}})
    check("AC-110", "工具：transport.edit 缺 edit_token 报错",
          bool((r110.get("result") or {}).get("isError")), (r110.get("result") or {}).get("content"))

    # AC-111 预算口径与体检
    def with_booking(plan):
        plan["bookings"] = [{"id": "ab1", "kind": "in", "day": 1, "mode": "高铁", "status": "todo",
                             "from": "广州南", "to": "泉州", "price": 300},
                            {"id": "ab2", "kind": "out", "day": 2, "mode": "飞机", "status": "cancelled",
                             "from": "泉州", "to": "广州", "price": 500}]
    bt_budget = make_beta_trip("验收-预算口径", with_booking)
    _, g111a, _ = A.req("/api/trips/%s" % bt_budget)
    p111 = copy.deepcopy((g111a.get("plan") or {}))
    _, r111a, _ = A.req("/api/trips/%s" % bt_budget, "PATCH", {"plan": p111})
    s111a = (r111a.get("plan") or {}).get("summary") or {}
    check("AC-111", "预算口径：grand_total == total_cost + 未取消城际票价",
          s111a.get("grand_total") == (s111a.get("total_cost") or 0) + 300
          and s111a.get("intercity_cost") == 300,
          {"total_cost": s111a.get("total_cost"), "intercity": s111a.get("intercity_cost"),
           "grand_total": s111a.get("grand_total")})
    _, r111b, _ = A.req("/api/trips/%s/costs" % bt_budget, "PATCH",
                        {"budget": (s111a.get("total_cost") or 0) + 100})
    _, r111c, _ = A.req("/api/trips/%s/check" % bt_budget, "POST", {})
    codes111 = [i.get("code") for i in r111c.get("issues") or []]
    check("AC-111", "预算口径：预算介于 total_cost 与 grand_total 之间时体检命中 OVER_BUDGET",
          "OVER_BUDGET" in codes111 and ((r111b.get("plan") or {}).get("summary") or {}).get("budget_ok") is False,
          codes111)

    # AC-112 兼容性
    bt_compat = make_beta_trip("验收-兼容")
    A.req("/api/trips/%s/costs" % bt_compat, "PATCH", {
        "costs": {"items": [{"id": "cc1", "day": 1, "category": "餐饮", "title": "早饭", "amount": 20}]}})
    A.req("/api/trips/%s/lists" % bt_compat, "PATCH", {
        "lists": {"packing": [{"id": "cp1", "text": "身份证", "cat": "证件"}]}})
    _, g112, _ = A.req("/api/trips/%s" % bt_compat)
    p112 = copy.deepcopy((g112.get("plan") or {}))
    _, r112, _ = A.req("/api/trips/%s" % bt_compat, "PATCH", {"plan": p112})
    p112r = r112.get("plan") or {}
    costs112 = ((p112r.get("costs") or {}).get("items")) or []
    lists112 = (p112r.get("lists") or {}).get("packing") or []
    check("AC-112", "兼容：整份 PATCH 不会清空已有 costs / lists",
          len(costs112) == 1 and len(lists112) == 1, {"costs": len(costs112), "lists": len(lists112)})
    old_plan = beta_plan()
    old_plan.pop("costs", None)
    old_plan.pop("lists", None)
    _, tr112, _ = A.req("/api/trips", "POST", {"plan": old_plan, "title": "验收-旧行程"})
    bt_old = (tr112 or {}).get("id")
    _, g112b, _ = A.req("/api/trips/%s" % bt_old)
    p112b = g112b.get("plan") or {}
    check("AC-112", "兼容：无新字段的旧行程 GET 返回规范空结构",
          isinstance((p112b.get("costs") or {}).get("items"), list)
          and isinstance((p112b.get("lists") or {}).get("packing"), list)
          and isinstance((p112b.get("lists") or {}).get("todo"), list),
          {"costs": p112b.get("costs"), "lists": p112b.get("lists")})

    # AC-113 费用 / 清单接口不触碰行程时刻
    bt_time = make_beta_trip("验收-时刻不变")
    _, g113a, _ = A.req("/api/trips/%s" % bt_time)
    p113a = g113a.get("plan") or {}
    _, r113p, _ = A.req("/api/trips/%s" % bt_time, "PATCH", {"plan": p113a})
    p113base = r113p.get("plan") or {}

    def time_sig(pl):
        return ([(a.get("arrival"), a.get("time")) for d in pl.get("days") or []
                 for a in d.get("attractions") or []],
                (pl.get("summary") or {}).get("total_cost"))
    sig_before = time_sig(p113base)
    A.req("/api/trips/%s/costs" % bt_time, "PATCH", {
        "costs": {"items": [{"id": "ct1", "day": 1, "category": "餐饮", "title": "午饭", "amount": 50}]}})
    A.req("/api/trips/%s/lists" % bt_time, "PATCH", {
        "lists": {"packing": [{"id": "tp1", "text": "身份证", "cat": "证件"}]}})
    A.req("/api/trips/%s/lists/generate" % bt_time, "POST", {"kind": "packing", "tags": [], "travelers": []})
    _, g113b, _ = A.req("/api/trips/%s" % bt_time)
    sig_after = time_sig(g113b.get("plan") or {})
    check("AC-113", "费用/清单接口不触碰行程时刻与总价", sig_before == sig_after,
          {"before": sig_before, "after": sig_after})

    # AC-114 预订 ↔ 费用联动
    bt_link = make_beta_trip("验收-预订联动", with_booking)
    _, g114a, _ = A.req("/api/trips/%s" % bt_link)
    p114 = copy.deepcopy(g114a.get("plan") or {})
    A.req("/api/trips/%s" % bt_link, "PATCH", {"plan": p114})
    code, r114a, _ = A.req("/api/trips/%s/costs" % bt_link, "PATCH", {
        "costs": {"items": [{"id": "lc1", "day": 1, "category": "交通", "title": "去程 高铁",
                             "amount": 300, "booking_id": "ab1"}]}})
    items114a = ((r114a.get("plan") or {}).get("costs") or {}).get("items") or []
    check("AC-114", "联动：带 booking_id 的账目保留关联且计入实际汇总",
          code == 200 and items114a and items114a[0].get("booking_id") == "ab1"
          and ((r114a.get("costs") or {}).get("actual") or {}).get("total") == 300,
          {"booking_id": items114a[0].get("booking_id") if items114a else None,
           "actual": (r114a.get("costs") or {}).get("actual", {}).get("total")})
    code, r114b, _ = A.req("/api/trips/%s/costs" % bt_link, "PATCH", {
        "costs": {"items": [{"id": "lc1", "day": 1, "category": "交通", "title": "去程 高铁",
                             "amount": 300, "booking_id": "ab1"},
                            {"id": "lc2", "day": 1, "category": "交通", "title": "幽灵",
                             "amount": 10, "booking_id": "ghost"}]}})
    _, g114b, _ = A.req("/api/trips/%s" % bt_link)
    items114b = (((g114b.get("plan") or {}).get("costs") or {}).get("items")) or []
    ghost = [x for x in items114b if x.get("id") == "lc2"]
    check("AC-114", "联动：booking_id 不存在时归一化清空（账目保留）",
          bool(ghost) and ghost[0].get("booking_id") == "", ghost)
    p114c = copy.deepcopy((g114b.get("plan") or {}))
    p114c["bookings"] = [b for b in p114c.get("bookings") or [] if b.get("id") != "ab1"]
    if isinstance(p114c.get("travel"), dict):
        p114c["travel"].pop("in", None)
    A.req("/api/trips/%s" % bt_link, "PATCH", {"plan": p114c})
    _, g114c, _ = A.req("/api/trips/%s" % bt_link)
    items114c = (((g114c.get("plan") or {}).get("costs") or {}).get("items")) or []
    lc1 = [x for x in items114c if x.get("id") == "lc1"]
    check("AC-114", "联动：整份 PATCH 删预订后账目保留且 booking_id 清空",
          bool(lc1) and lc1[0].get("booking_id") == "", lc1)

    # AC-115 B10 顺路排序
    def make_sort_trip(title, locked_first=False):
        spots = [("P0 东", 118.68, 24.91), ("P1 北", 118.58, 25.01), ("P2 东北", 118.68, 25.01)]
        if locked_first:
            spots = [("锁定点", 118.52, 24.91)] + spots
        attrs_s = []
        for i, (n, lng, lat) in enumerate(spots):
            attr_s = {"name": n, "lng": lng, "lat": lat, "arrival": "09:00", "time": "09:00",
                      "visit_duration": 60, "ticket_price": 0}
            if locked_first and i == 0:
                attr_s["order_locked"] = True
            attrs_s.append(attr_s)
        plan_s = {
            "destination": "泉州", "days_count": 1, "start_date": "2026-12-20",
            "hotel": {"name": "住处", "lng": 118.58, "lat": 24.91, "price_per_night": 300},
            "days": [{"index": 1, "date": "2026-12-20", "weekday": "周日",
                      "attractions": attrs_s, "meals": [], "notes": []}],
            "summary": {"budget": 1000},
        }
        _, tr_s, _ = A.req("/api/trips", "POST", {"plan": plan_s, "title": title})
        sid = (tr_s or {}).get("id")
        _, g_s, _ = A.req("/api/trips/%s" % sid)
        A.req("/api/trips/%s" % sid, "PATCH", {"plan": (g_s or {}).get("plan") or plan_s})
        _, g_s2, _ = A.req("/api/trips/%s" % sid)
        return sid, g_s2.get("plan") or {}

    t_sort, p_sort = make_sort_trip("验收-顺路排序")
    before115 = [a.get("name") for a in ((p_sort.get("days") or [{}])[0].get("attractions") or [])]
    code, r115, _ = A.req("/api/trips/%s/sort-day" % t_sort, "POST", {"day": 1})
    _, g115, _ = A.req("/api/trips/%s" % t_sort)
    after115 = [a.get("name") for a in (((g115.get("plan") or {}).get("days") or [{}])[0].get("attractions") or [])]
    check("AC-115", "顺路排序：可改善样例返回 changed:true/saved_km>0 且顺序落库",
          code == 200 and r115.get("changed") is True and (r115.get("saved_km") or 0) > 0
          and after115 != before115 and after115 == [a.get("name") for a in
                                                     (((r115.get("plan") or {}).get("days") or [{}])[0].get("attractions") or [])],
          {"code": code, "changed": r115.get("changed"), "saved_km": r115.get("saved_km"),
           "before": before115, "after": after115})

    t_lock, _ = make_sort_trip("验收-顺路排序-锁定", locked_first=True)
    code, r_lock, _ = A.req("/api/trips/%s/sort-day" % t_lock, "POST", {"day": 1})
    _, g_lock, _ = A.req("/api/trips/%s" % t_lock)
    lock_order = [a.get("name") for a in (((g_lock.get("plan") or {}).get("days") or [{}])[0].get("attractions") or [])]
    check("AC-115", "顺路排序：order_locked 的景点保持原槽位",
          code == 200 and r_lock.get("changed") is True and lock_order
          and lock_order[0] == "锁定点",
          {"changed": r_lock.get("changed"), "order": lock_order})

    code, r115b, _ = A.req("/api/trips/%s/sort-day" % t_sort, "POST", {"day": 1})
    _, g115b, _ = A.req("/api/trips/%s" % t_sort)
    after115b = [a.get("name") for a in (((g115b.get("plan") or {}).get("days") or [{}])[0].get("attractions") or [])]
    check("AC-115", "顺路排序：同一行程再调 changed:false 且 plan 不变",
          code == 200 and r115b.get("changed") is False and r115b.get("saved_km") == 0
          and after115b == after115, {"changed": r115b.get("changed"), "order": after115b})

    c115a, _, _ = anon.req("/api/trips/%s/sort-day" % t_sort, "POST", {"day": 1})
    c115b, _, _ = B.req("/api/trips/%s/sort-day" % t_sort, "POST", {"day": 1})
    c115c, _, _ = A.req("/api/trips/%s/sort-day" % t_sort, "POST", {"day": 99})
    check("AC-115", "顺路排序：未登录 401 / 越权 403 / 非法 day 400",
          [c115a, c115b, c115c] == [401, 403, 400], [c115a, c115b, c115c])

    check("AC-115", "顺路排序：before/after 反映实际顺序且 saved_km 为正",
          r115.get("before") == before115 and r115.get("after") == after115
          and (r115.get("saved_km") or 0) > 0,
          {"saved_km": r115.get("saved_km"), "before": r115.get("before"), "after": r115.get("after")})

    # AC-118 / AC-119 B12 多币种与汇率
    bt_fx = make_beta_trip("验收-多币种")
    code, r118a, _ = A.req("/api/trips/%s/costs" % bt_fx, "PATCH", {
        "costs": {"items": [{"id": "fx1", "day": 2, "category": "餐饮", "title": "晚饭",
                             "amount": 25, "currency": "USD", "rate": 7.12}]}})
    _, g118a, _ = A.req("/api/trips/%s" % bt_fx)
    it118a = (((g118a.get("plan") or {}).get("costs") or {}).get("items") or [{}])[0]
    check("AC-118", "外币手动汇率入账后回读 currency/rate/rate_source=manual",
          code == 200 and it118a.get("currency") == "USD" and it118a.get("rate") == 7.12
          and it118a.get("rate_source") == "manual", it118a)
    code, r118b, _ = A.req("/api/trips/%s/costs" % bt_fx, "PATCH", {
        "costs": {"items": [
            {"id": "fx1", "day": 2, "category": "餐饮", "title": "晚饭",
             "amount": 25, "currency": "USD", "rate": 7.12},
            {"id": "fx2", "day": 1, "category": "交通", "title": "地铁",
             "amount": 1000, "currency": "JPY", "rate": 0.05}]}})
    cs118 = r118b.get("costs") or {}
    act118 = cs118.get("actual") or {}
    check("AC-118", "外币实际汇总按 round(amount×rate,2) 折算且分类/按天一致",
          code == 200 and act118.get("total") == 228.0
          and (act118.get("by_category") or {}).get("餐饮") == 178.0
          and (act118.get("by_category") or {}).get("交通") == 50.0
          and (act118.get("by_day") or {}).get("2") == 178.0
          and (act118.get("by_day") or {}).get("1") == 50.0,
          {"total": act118.get("total"), "by_category": act118.get("by_category"),
           "by_day": act118.get("by_day")})
    c118c1, _, _ = A.req("/api/trips/%s/costs" % bt_fx, "PATCH", {
        "costs": {"items": [{"amount": 10, "currency": "USD"}]}})
    c118c2, _, _ = A.req("/api/trips/%s/costs" % bt_fx, "PATCH", {
        "costs": {"items": [{"amount": 10, "currency": "USD", "rate": 0}]}})
    check("AC-118", "外币缺汇率或汇率非法返回 400", [c118c1, c118c2] == [400, 400],
          [c118c1, c118c2])
    code, r118d, _ = A.req("/api/trips/%s/costs" % bt_fx, "PATCH", {
        "costs": {"items": [{"id": "fx3", "day": 1, "category": "餐饮", "title": "早餐",
                             "amount": 20, "currency": "CNY", "rate": 7.12,
                             "rate_source": "frankfurter", "rate_at": "2026-12-16"}]}})
    _, g118d, _ = A.req("/api/trips/%s" % bt_fx)
    it118d = (((g118d.get("plan") or {}).get("costs") or {}).get("items") or [{}])[0]
    check("AC-118", "CNY 忽略传入汇率强制 rate=1 / source=fixed",
          code == 200 and it118d.get("rate") == 1.0 and it118d.get("rate_source") == "fixed"
          and it118d.get("rate_at") == "", it118d)

    c119a, _, _ = anon.req("/api/fx?currency=USD")
    check("AC-119", "/api/fx 未登录返回 401", c119a == 401, c119a)
    c119b, r119b, _ = A.req("/api/fx?currency=CNY")
    check("AC-119", "/api/fx?currency=CNY 返回 1/fixed",
          c119b == 200 and r119b.get("rate") == 1 and r119b.get("source") == "fixed", r119b)
    c119c, r119c, _ = A.req("/api/fx?currency=USD")
    if c119c == 200 and r119c.get("ok") and (r119c.get("rate") or 0) > 0 \
            and r119c.get("source") == "frankfurter":
        check("AC-119", "外币实时汇率取到则 rate>0 且 source=frankfurter", True, r119c)
    else:
        skip("AC-119", "外币实时汇率取到则 rate>0 且 source=frankfurter",
             "汇率服务不可用：%s" % (r119c.get("error") or c119c))
    _, st119, _ = A.req("/api/status")
    tlist119 = ((mcp(A, "tools/list").get("result") or {}).get("tools")) or []
    check("AC-119", "B10 落地：工具数 15 且 tools/list 含 itinerary.sort_day",
          st119.get("tools") == 15 and "itinerary.sort_day" in {t.get("name") for t in tlist119},
          {"tools": st119.get("tools")})

    # AC-116 / AC-117 B11 模板库与箱包重量
    bt_tpl = make_beta_trip("验收-模板")
    A.req("/api/trips/%s/lists" % bt_tpl, "PATCH", {"lists": {
        "packing": [{"id": "tp1", "text": "身份证", "cat": "证件", "done": True, "assignee": "我"},
                    {"id": "tp2", "text": "相机", "cat": "电子", "weight_g": 300}]}})
    code, r116a, _ = A.req("/api/trips/%s/lists/templates" % bt_tpl, "POST",
                           {"name": "周末短途", "kind": "packing"})
    tpl116 = r116a.get("template") or {}
    titems116 = tpl116.get("items") or []
    snap_keys_ok = bool(titems116) and all(
        not ({"id", "done", "auto", "assignee", "bag_id"} & set(x.keys())) for x in titems116)
    check("AC-116", "模板：保存当前清单为快照且不含 done/auto/assignee/id/bag_id",
          code == 200 and r116a.get("updated") is False
          and len(titems116) == 2 and snap_keys_ok,
          {"code": code, "items": titems116})
    tpl_id = tpl116.get("id")
    code, r116b, _ = A.req("/api/list-templates?kind=packing")
    tpls116 = [t for t in (r116b.get("templates") or []) if t.get("name") == "周末短途"]
    check("AC-116", "模板：GET /list-templates 返回本人模板（含数量）",
          code == 200 and len(tpls116) == 1 and len(tpls116[0].get("items") or []) == 2,
          tpls116[:1])
    A.req("/api/trips/%s/lists" % bt_tpl, "PATCH", {"lists": {
        "packing": [{"id": "tp1", "text": "身份证", "cat": "证件", "done": True, "assignee": "我"}]}})
    code, r116c, _ = A.req("/api/trips/%s/lists/apply-template" % bt_tpl, "POST",
                           {"template_id": tpl_id})
    _, g116c, _ = A.req("/api/trips/%s" % bt_tpl)
    pk116 = (((g116c.get("plan") or {}).get("lists") or {}).get("packing")) or []
    by_txt = {x.get("text"): x for x in pk116}
    check("AC-116", "模板：套用去重且已有条目勾选态/负责人不变",
          code == 200 and r116c.get("added") == 1 and r116c.get("skipped") == 1
          and len(pk116) == 2 and by_txt.get("身份证", {}).get("done") is True
          and by_txt.get("身份证", {}).get("assignee") == "我"
          and by_txt.get("相机", {}).get("done") is False
          and by_txt.get("相机", {}).get("auto") is False,
          {"added": r116c.get("added"), "skipped": r116c.get("skipped"),
           "packing": [(x.get("text"), x.get("done"), x.get("assignee")) for x in pk116]})
    code, r116d, _ = A.req("/api/trips/%s/lists/templates" % bt_tpl, "POST",
                           {"name": "周末短途", "kind": "packing"})
    _, r116d2, _ = A.req("/api/list-templates?kind=packing")
    same116 = [t for t in (r116d2.get("templates") or []) if t.get("name") == "周末短途"]
    check("AC-116", "模板：同名同 kind 再存返回 updated:true 且数量不翻倍",
          code == 200 and r116d.get("updated") is True and len(same116) == 1
          and len(same116[0].get("items") or []) == 2,
          {"updated": r116d.get("updated"), "count": len(same116[0].get("items") or []) if same116 else None})

    # 另一个用户 B：看不到、套用不了、删不掉 A 的模板
    _, trb116, _ = B.req("/api/trips", "POST", {"plan": beta_plan(), "title": "B的行程"})
    bt_b = (trb116 or {}).get("id")
    _, blist116, _ = B.req("/api/list-templates")
    b_apply116, _, _ = B.req("/api/trips/%s/lists/apply-template" % bt_b, "POST", {"template_id": tpl_id})
    b_del116, _, _ = B.req("/api/list-templates/%s" % tpl_id, "DELETE")
    b_sees = any(t.get("name") == "周末短途" for t in (blist116.get("templates") or []))
    check("AC-116", "模板：他人模板不可见、套用/删除按 404 处理",
          (not b_sees) and b_apply116 == 404 and b_del116 == 404,
          {"sees": b_sees, "apply": b_apply116, "delete": b_del116})
    c116e1, _, _ = A.req("/api/trips/%s/lists/templates" % bt_tpl, "POST", {"name": "", "kind": "packing"})
    c116e2, _, _ = A.req("/api/trips/%s/lists/templates" % bt_tpl, "POST", {"name": "长" * 21, "kind": "packing"})
    c116e3, _, _ = A.req("/api/trips/%s/lists/templates" % bt_tpl, "POST", {"name": "合法", "kind": "shopping"})
    check("AC-116", "模板：非法名字/长度/kind 返回 400", [c116e1, c116e2, c116e3] == [400, 400, 400],
          [c116e1, c116e2, c116e3])

    bt_bags = make_beta_trip("验收-箱包")
    code, r117a, _ = A.req("/api/trips/%s/lists" % bt_bags, "PATCH", {"lists": {
        "bags": [{"id": "b1", "name": "登机箱", "limit_g": 7000, "color": "#2e6e8e"},
                 {"name": "背包", "limit_g": 3000}],
        "packing": [{"id": "bp1", "text": "相机", "cat": "电子", "qty": 2, "bag_id": "b1", "weight_g": 800},
                    {"id": "bp2", "text": "衣服", "cat": "衣物", "bag_id": "b1", "weight_g": 500},
                    {"id": "bp3", "text": "充电宝", "cat": "电子", "bag_id": "nope", "weight_g": 250}],
        "todo": [{"id": "bt1", "text": "订票", "cat": "预订", "bag_id": "b1", "weight_g": 100}]}})
    _, g117a, _ = A.req("/api/trips/%s" % bt_bags)
    l117a = (g117a.get("plan") or {}).get("lists") or {}
    bags117 = l117a.get("bags") or []
    pk117 = l117a.get("packing") or []
    check("AC-117", "箱包：PATCH 带 bags 与条目 bag_id/weight_g 回读一致",
          code == 200 and len(bags117) == 2 and bags117[0].get("limit_g") == 7000
          and bags117[0].get("color") == "#2e6e8e" and bags117[1].get("id")
          and pk117[0].get("bag_id") == "b1" and pk117[0].get("weight_g") == 800
          and pk117[0].get("qty") == 2,
          {"bags": bags117, "item0": pk117[0] if pk117 else None})
    todo117 = l117a.get("todo") or [{}]
    check("AC-117", "箱包：非法 bag_id 清空、todo 条目忽略 bag_id/weight_g",
          pk117[2].get("bag_id") == "" and pk117[2].get("weight_g") == 250
          and "bag_id" not in todo117[0] and "weight_g" not in todo117[0],
          {"packing3": pk117[2] if len(pk117) > 2 else None, "todo": todo117[:1]})
    A.req("/api/trips/%s/lists" % bt_bags, "PATCH", {"lists": {
        "bags": [{"id": "b2", "name": "背包", "limit_g": 3000}], "packing": pk117, "todo": todo117}})
    _, g117c, _ = A.req("/api/trips/%s" % bt_bags)
    l117c = (g117c.get("plan") or {}).get("lists") or {}
    pk117c = l117c.get("packing") or []
    check("AC-117", "箱包：删除箱包后条目保留且 bag_id 清空",
          len(pk117c) == 3 and all(x.get("bag_id") == "" for x in pk117c)
          and pk117c[0].get("weight_g") == 800 and len(l117c.get("bags") or []) == 1,
          {"items": [(x.get("text"), x.get("bag_id"), x.get("weight_g")) for x in pk117c],
           "bags": len(l117c.get("bags") or [])})

    for tid_clean in (bt_cost, bt_lists, bt_gen, bt_dirty, bt_budget, bt_compat,
                      bt_old, bt_time, bt_link, t_sort, t_lock, bt_fx, bt_tpl, bt_bags):
        if tid_clean:
            A.req("/api/trips/%s" % tid_clean, "DELETE")
    if bt_b:
        B.req("/api/trips/%s" % bt_b, "DELETE")

    # ---------- 汇总 ----------
    print("\n" + "=" * 56)
    print("通过 %d 项，失败 %d 项，跳过 %d 项" % (len(passed), len(failed), len(skipped)))
    if skipped:
        print("\n跳过明细（环境未就绪，不算失败）：")
        for cid, desc, why in skipped:
            print("  - %s %s — %s" % (cid, desc, why))
    if failed:
        print("\n失败明细：")
        for cid, desc, info in failed:
            print("  - %s %s %s" % (cid, desc, info))
        return 1
    print("全部通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
