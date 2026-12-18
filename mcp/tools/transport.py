# -*- coding: utf-8 -*-
"""交通修改：市内三层继承（整趟 / 当天 / 单段）、酒店往返段与城际 booking。

`apply` 只改 plan 本身，重算交给 recalc.recompute；工具入口负责读令牌、落计划、
重算并返回整份 plan。
"""
import copy
import time

import db
from ..registry import ToolError, register
from . import bookings as bookings_mod
from .recalc import recompute

LOCAL_MODES = ("步行", "公交", "地铁", "打车", "自驾")
SCOPES = ("trip", "day", "leg", "hotel")
_BOOKING_FIELDS = ("kind", "mode", "from", "to", "depart_date", "depart",
                   "arrive_date", "arrive", "code", "seat", "price", "status",
                   "day", "travelers", "note", "segments", "files", "confirm", "url")


def _mode(value, allow_empty=True):
    mode = str(value or "").strip()
    if mode and mode not in LOCAL_MODES:
        raise ToolError("出行方式只能是：步行 / 公交 / 地铁 / 打车 / 自驾")
    if not mode and not allow_empty:
        raise ToolError("缺少出行方式 mode")
    return mode


def _find_day(plan, day):
    if day in (None, ""):
        raise ToolError("需要指出是哪一天（day）")
    try:
        idx = int(day)
    except (TypeError, ValueError):
        raise ToolError("day 必须是天序号")
    for d in plan.get("days") or []:
        if int(d.get("index") or 0) == idx:
            return d
    raise ToolError("没有第 %s 天" % day)


def _trip_mode(plan):
    mode = str(plan.get("local_transport") or "").strip()
    if mode:
        return mode
    for d in plan.get("days") or []:
        own = str(d.get("transportation") or "").strip()
        if own:
            return own
    return "公交"


def _day_mode(plan, day):
    return str(day.get("transportation") or "").strip() or _trip_mode(plan)


def _set_mode(plan, payload):
    scope = str(payload.get("scope") or "trip").strip()
    if scope not in SCOPES:
        raise ToolError("scope 只能是 trip / day / leg / hotel")
    mode = _mode(payload.get("mode"))

    if scope == "trip":
        if not mode:
            raise ToolError("整趟默认方式不能为空")
        plan["local_transport"] = mode
        return "整趟默认改为「%s」，单独设过的天和段没动" % mode

    day = _find_day(plan, payload.get("day"))
    idx = day.get("index")

    if scope == "day":
        inherit = (not mode) or mode == _trip_mode(plan)
        day["transportation"] = "" if inherit else mode
        if inherit:
            return "D%s 回到跟随整趟（%s）" % (idx, _trip_mode(plan))
        return "D%s 单独用「%s」，其它天不动" % (idx, mode)

    if scope == "leg":
        to = str(payload.get("to") or "").strip()
        if not to:
            raise ToolError("改单个路段需要传到达景点名 to")
        target = None
        for a in (day.get("attractions") or []) + (day.get("meals") or []):
            if a.get("name") == to:
                target = a
                break
        if target is None:
            raise ToolError("D%s 没有叫「%s」的景点或餐厅" % (idx, to))
        if not mode or mode == _day_mode(plan, day):
            target.pop("transit_manual", None)
            return "D%s「%s」这段回到跟随当天（%s）" % (idx, to, _day_mode(plan, day))
        target["transit_manual"] = mode
        return "D%s「%s」这段单独用「%s」" % (idx, to, mode)

    # scope == "hotel"
    which = str(payload.get("which") or "").strip()
    if which not in ("in", "out"):
        raise ToolError("改酒店往返段需要传 which=in（住处→首站）或 out（末站→住处）")
    if not day.get("hotel_leg"):
        raise ToolError("D%s 这天没有住宿往返段（先填住宿并排点位）" % idx)
    if not mode or mode == _day_mode(plan, day):
        day.pop("hotel_mode", None)
        return "D%s 住宿往返段回到跟随当天（%s）" % (idx, _day_mode(plan, day))
    day["hotel_mode"] = mode
    return "D%s 住宿往返段单独用「%s」" % (idx, mode)


def _booking_label(b):
    frm = str(b.get("from") or "").strip() or "?"
    to = str(b.get("to") or "").strip() or "?"
    return "%s %s → %s" % (b.get("mode") or "交通", frm, to)


def _clean_booking_payload(payload, plan):
    days = plan.get("days") or []
    valid_days = {int(d.get("index") or i + 1) for i, d in enumerate(days)}
    out = {}
    for key in _BOOKING_FIELDS:
        if key not in payload or payload.get(key) is None:
            continue
        val = payload.get(key)
        if key == "status":
            if val not in bookings_mod.STATUS:
                raise ToolError("状态只能是 todo / confirmed / cancelled")
            out["status"] = val
        elif key == "kind":
            out["kind"] = val if val in ("in", "out", "x") else "x"
        elif key == "day":
            try:
                dnum = int(val)
            except (TypeError, ValueError):
                raise ToolError("day 必须是天序号")
            if dnum not in valid_days:
                raise ToolError("日期超出范围：D%s" % val)
            out["day"] = dnum
        elif key in ("price",):
            try:
                price = int(round(float(val)))
            except (TypeError, ValueError):
                raise ToolError("票价必须是数字")
            if price < 0:
                raise ToolError("票价不能是负数")
            out["price"] = price
        elif key == "travelers":
            if isinstance(val, str):
                travelers = [x.strip() for x in val.replace("，", "、").replace(",", "、").split("、")]
            else:
                travelers = [str(x).strip() for x in (val or [])]
            out["travelers"] = [x for x in travelers if x][:12]
        elif key == "files":
            out["files"] = val
        elif key == "segments":
            out["segments"] = val
        elif key == "mode":
            out["mode"] = str(val or "").strip() or "高铁"
        else:
            out[key] = str(val).strip() if isinstance(val, (str, int, float)) else val
    return out


def _save_booking(plan, payload, bid=None):
    bookings_mod.ensure(plan)
    booking_id = str(bid or payload.get("booking_id") or "").strip()
    changes = _clean_booking_payload(payload, plan)
    if booking_id:
        target = next((b for b in plan["bookings"] if b.get("id") == booking_id), None)
        if target is None:
            raise ToolError("找不到这段城际交通：%s" % booking_id)
        for key, val in changes.items():
            target[key] = val
        bookings_mod.ensure(plan)
        return "已更新城际交通：%s" % _booking_label(target)

    days = plan.get("days") or []
    kind = changes.get("kind") or "x"
    day = changes.get("day")
    if day is None:
        if kind == "in":
            day = (days[0].get("index") if days else 1)
        elif kind == "out":
            day = (days[-1].get("index") if days else 1)
        else:
            day = (days[0].get("index") if days else 1)
    used = {b.get("id") for b in plan["bookings"]}
    new_id = "bk%d" % int(time.time() * 1000)
    while new_id in used:
        new_id += "x"
    fresh = bookings_mod._blank(kind, day, changes.get("mode") or "高铁")  # noqa: SLF001
    fresh["id"] = new_id
    fresh.update(changes)
    fresh["day"] = day
    plan["bookings"].append(fresh)
    bookings_mod.ensure(plan)
    saved = next((b for b in plan["bookings"] if b.get("id") == new_id), fresh)
    return "已保存城际交通：%s" % _booking_label(saved)


def _delete_booking(plan, payload, bid=None):
    booking_id = str(bid or payload.get("booking_id") or "").strip()
    if not booking_id:
        raise ToolError("要删哪一段？缺少 booking_id")
    bookings_mod.ensure(plan)
    if not bookings_mod.remove(plan, booking_id):
        raise ToolError("找不到这段城际交通：%s" % booking_id)
    return "已删除这段城际交通"


def apply(plan, action, payload=None, **kw):
    """纯函数：就地修改 plan，返回 (plan, 人话消息)。"""
    body = dict(payload or {})
    body.update(kw)
    if action == "set_mode":
        msg = _set_mode(plan, body)
    elif action == "save_booking":
        msg = _save_booking(plan, body)
    elif action == "delete_booking":
        msg = _delete_booking(plan, body)
    else:
        raise ToolError("不支持的交通操作：%s（只支持 set_mode / save_booking / delete_booking）"
                        % action)
    bookings_mod.ensure(plan)
    return plan, msg


_SCHEMA = {
    "type": "object",
    "properties": {
        "edit_token": {"type": "string",
                       "description": "本轮修改令牌，来自「当前行程」摘要末尾的 [本轮修改令牌]"},
        "action": {"type": "string", "enum": ["set_mode", "save_booking", "delete_booking"],
                   "description": "set_mode 改市内交通方式 / save_booking 新增或修改城际段 / delete_booking 删除城际段"},
        "scope": {"type": "string", "enum": ["trip", "day", "leg", "hotel"],
                  "description": "set_mode 时改哪一层：trip 整趟默认 / day 某天 / leg 某两个地点之间（景点或餐厅）/ hotel 住宿往返段"},
        "mode": {"type": "string",
                 "description": "出行方式：步行 / 公交 / 地铁 / 打车 / 自驾；day/leg/hotel 层传空串=恢复继承"},
        "day": {"type": "integer", "description": "天序号（scope=day/leg/hotel 或 booking 所属天时必填）"},
        "to": {"type": "string",
               "description": "到达地：scope=leg 时填到达的景点或餐厅名；save_booking 时填到达站/城市"},
        "which": {"type": "string", "enum": ["in", "out"],
                  "description": "scope=hotel 时必填：in=住处→首站，out=末站→住处"},
        "booking_id": {"type": "string", "description": "save_booking 要改的段 id（不填=新增）；delete_booking 必填"},
        "kind": {"type": "string", "enum": ["in", "out", "x"], "description": "去程 in / 返程 out / 城际段 x"},
        "from": {"type": "string", "description": "出发地"},
        "depart_date": {"type": "string", "description": "出发日期 YYYY-MM-DD"},
        "depart": {"type": "string", "description": "出发时刻 HH:MM"},
        "arrive_date": {"type": "string", "description": "到达日期 YYYY-MM-DD"},
        "arrive": {"type": "string", "description": "到达时刻 HH:MM"},
        "code": {"type": "string", "description": "车次 / 航班号，没给就留空，不编"},
        "seat": {"type": "string", "description": "座位"},
        "price": {"type": "number", "description": "票价（元），没给就留空，不编"},
        "status": {"type": "string", "enum": ["todo", "confirmed", "cancelled"],
                   "description": "todo 未订 / confirmed 已确认 / cancelled 已取消"},
        "travelers": {"type": "array", "items": {"type": "string"}, "description": "旅客"},
        "confirm": {"type": "string", "description": "确认号 / 订单号"},
        "url": {"type": "string", "description": "订单链接"},
        "note": {"type": "string", "description": "备注"},
        "segments": {"type": "array", "items": {"type": "object"},
                     "description": "中转段 [{from,to,code,depart,arrive,seat}]"},
        "files": {"type": "array", "items": {"type": "object"},
                  "description": "附件 [{name,url}]"},
    },
    "required": ["edit_token", "action"],
}


@register("transport.edit",
          "修改这份行程的交通：市内交通方式（set_mode，整趟/当天/单段/酒店往返四层）、"
          "新增或修改城际段（save_booking）、删除城际段（delete_booking）。"
          "只改用户明确提到的那一层和那一天；班次、座位、票价没给就留空，不要编造；"
          "改完整份行程会重新计算时刻。回复说「已改为 / 已保存 / 已删除」，"
          "绝不能说「已订票 / 已出票 / 已付款」。",
          _SCHEMA)
def edit(edit_token, action, scope=None, mode=None, day=None, to=None, which=None,
         booking_id=None, **kw):
    scope_row = db.get_edit_scope(edit_token)
    if not scope_row:
        raise ToolError("修改令牌无效或已过期，请让用户重新发起这一轮")
    trip = db.get_trip(scope_row["trip_id"], scope_row["user_id"])
    if not trip or not trip.get("plan"):
        raise ToolError("这份行程不存在或已被删除")

    plan = copy.deepcopy(trip["plan"])
    bookings_mod.ensure(plan)
    payload = {}
    for key, val in (("scope", scope), ("mode", mode), ("day", day), ("to", to),
                     ("which", which), ("booking_id", booking_id)):
        if val is not None:
            payload[key] = val
    for key, val in kw.items():
        if val is not None:
            payload[key] = val

    if action not in ("set_mode", "save_booking", "delete_booking"):
        raise ToolError("不支持的交通操作：%s" % action)
    plan, msg = apply(plan, action, payload)
    fresh = recompute(plan)
    return {"plan": fresh, "section": "transport", "message": msg}
