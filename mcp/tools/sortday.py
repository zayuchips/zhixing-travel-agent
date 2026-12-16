# -*- coding: utf-8 -*-
"""一天的顺路排序：最近邻初始化 + 2-opt，按球面直线距离优化。

只重排未锁定景点的槽位；三餐、备注、锁定景点与住宿都不动。
不调路网距离矩阵，重算仍交给 recalc.recompute 按真实路网/估算口径走。
"""
import copy

import db
from ..registry import ToolError, register
from . import bookings as bookings_mod
from . import schedule
from .recalc import recompute

THRESHOLD_KM = 0.2


class SortError(ValueError):
    """接口层可直接回 400 的可读错误。"""


def _coord(obj):
    if isinstance(obj, dict):
        return (obj.get("lng"), obj.get("lat"))
    if isinstance(obj, (list, tuple)) and len(obj) >= 2:
        return (obj[0], obj[1])
    return (None, None)


def _dist(a, b):
    got = schedule.distance_km(a, b)
    return got if got is not None else 0.0


def _path_cost(order, pts, anchor):
    if not order:
        return 0.0
    cost = 0.0
    if anchor is not None:
        cost += _dist(anchor, pts[order[0]])
    for i in range(1, len(order)):
        cost += _dist(pts[order[i - 1]], pts[order[i]])
    if anchor is not None:
        cost += _dist(pts[order[-1]], anchor)
    return cost


def _nearest_neighbor(pts, anchor):
    n = len(pts)
    remaining = set(range(n))
    order = []
    cur = anchor
    if cur is None and remaining:
        cur = pts[0]
        order.append(0)
        remaining.remove(0)
    while remaining:
        nxt = min(sorted(remaining), key=lambda j: (_dist(cur, pts[j]), j))
        order.append(nxt)
        remaining.remove(nxt)
        cur = pts[nxt]
    return order


def optimize_order(points, anchor=None):
    """返回点的下标顺序：最近邻初始化 → 2-opt 反复翻转子段直到不能再缩短。

    anchor 存在时视角为「从住处出发、最后回到住处」的闭环，首尾锚点固定；
    不存在时按开放路径优化。不保证全局最优。
    """
    pts = [_coord(p) for p in points]
    if len(pts) <= 1:
        return list(range(len(pts)))
    best = _nearest_neighbor(pts, anchor)
    if len(pts) == 2:
        alt = [best[1], best[0]]
        return alt if _path_cost(alt, pts, anchor) + 1e-9 < _path_cost(best, pts, anchor) else best
    improved = True
    while improved:
        improved = False
        cur_cost = _path_cost(best, pts, anchor)
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                cand = best[:i] + list(reversed(best[i:j + 1])) + best[j + 1:]
                if _path_cost(cand, pts, anchor) + 1e-9 < cur_cost:
                    best = cand
                    improved = True
                    break
            if improved:
                break
    return best


def _rows(day):
    groups = (("a", day.get("attractions") or []),
              ("m", day.get("meals") or []),
              ("n", day.get("notes") or []))
    rows = [(k, it) for k, arr in groups for it in arr]
    if any(it.get("seq") is None for _k, it in rows):
        def fallback(row):
            kind, it = row
            if kind == "n":
                return 24 * 60 + 1
            return schedule.parse_hm(it.get("arrival") or it.get("time") or "", 0)
        for pos, (_k, it) in enumerate(sorted(rows, key=fallback)):
            it["seq"] = pos
    rows.sort(key=lambda r: r[1].get("seq", 0))
    return rows


def _anchor_of(day, plan):
    lng, lat = _coord(day.get("hotel_coord"))
    if lng is not None and lat is not None:
        return (lng, lat)
    lng, lat = _coord(plan.get("hotel") or {})
    if lng is not None and lat is not None:
        return (lng, lat)
    return None


def sort_day(plan, day_idx):
    """纯函数：返回 {plan, changed, saved_km, before, after, message}；不修改输入。"""
    work = copy.deepcopy(plan or {})
    days = work.get("days") or []
    try:
        target = int(day_idx)
    except (TypeError, ValueError):
        raise SortError("day 必须是天序号")
    day = next((d for d in days if int(d.get("index") or 0) == target), None)
    if day is None:
        raise SortError("没有第 %s 天" % day_idx)

    rows = _rows(day)
    movable_pos, points, movable_names = [], [], []
    for pos, (kind, it) in enumerate(rows):
        if kind != "a":
            continue
        if it.get("skipped") or it.get("order_locked"):
            continue
        pt = _coord(it)
        if pt[0] is None or pt[1] is None:
            continue
        movable_pos.append(pos)
        points.append(pt)
        movable_names.append(it.get("name") or "")

    if len(movable_pos) < 2:
        return {"plan": work, "changed": False, "saved_km": 0.0,
                "before": movable_names, "after": movable_names,
                "message": "至少需要 2 个未锁定的景点才需要排序"}

    anchor = _anchor_of(day, work)
    order = optimize_order(points, anchor)
    before_cost = _path_cost(list(range(len(points))), points, anchor)
    after_cost = _path_cost(order, points, anchor)
    saved = round(before_cost - after_cost, 2)
    after_names = [movable_names[j] for j in order]

    if saved < THRESHOLD_KM:
        return {"plan": work, "changed": False, "saved_km": 0.0,
                "before": movable_names, "after": movable_names,
                "message": "顺序已经比较顺路，没有调整"}

    original = {pos: rows[pos] for pos in movable_pos}
    new_rows = list(rows)
    for out_i, slot_pos in enumerate(movable_pos):
        src_pos = movable_pos[order[out_i]]
        new_rows[slot_pos] = original[src_pos]
    for pos, (_k, it) in enumerate(new_rows):
        it["seq"] = pos
    day["attractions"] = [it for k, it in new_rows if k == "a"]
    day["meals"] = [it for k, it in new_rows if k == "m"]
    if "notes" in day:
        day["notes"] = [it for k, it in new_rows if k == "n"]
    return {"plan": work, "changed": True, "saved_km": saved,
            "before": movable_names, "after": after_names,
            "message": "已按顺路重排：直线距离少约 %s km；时刻与通勤已按真实路网重算"
                       % ("%g" % saved)}


_SCHEMA = {
    "type": "object",
    "properties": {
        "edit_token": {"type": "string",
                       "description": "本轮修改令牌，来自「当前行程」摘要末尾的 [本轮修改令牌]"},
        "day": {"type": "integer", "description": "要顺路排序的是第几天（1 起）"},
    },
    "required": ["edit_token", "day"],
}


@register("itinerary.sort_day",
          "把某一天的景点按直线距离顺路排序（最近邻 + 2-opt）：只重排未锁定的景点，"
          "三餐/备注/锁定景点/住宿都不动；排完会重新计算时刻与通勤。"
          "用户说「第 X 天太绕了 / 帮我顺路排一下」时调用；不知道哪天先问。"
          "回复只说是否调整、省了多少直线公里，不能说「按实时路况优化」；没有改善就直说已经比较顺。",
          _SCHEMA)
def sort_day_tool(edit_token, day=None):
    scope = db.get_edit_scope(edit_token)
    if not scope:
        raise ToolError("修改令牌无效或已过期，请让用户重新发起这一轮")
    trip = db.get_trip(scope["trip_id"], scope["user_id"])
    if not trip or not trip.get("plan"):
        raise ToolError("这份行程不存在或已被删除")
    if day is None:
        raise ToolError("要排哪一天？缺少 day（第几天）")
    plan = copy.deepcopy(trip["plan"])
    bookings_mod.ensure(plan)
    try:
        res = sort_day(plan, day)
    except SortError as e:
        raise ToolError(str(e))
    if not res["changed"]:
        out = res["plan"]
        out["revise_note"] = res["message"]
        out["sort_changed"] = False
        out["saved_km"] = 0
        return out
    fresh = recompute(res["plan"])
    fresh["revise_note"] = res["message"]
    fresh["revised"] = True
    fresh["sort_changed"] = True
    fresh["saved_km"] = res["saved_km"]
    return fresh
