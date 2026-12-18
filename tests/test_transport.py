# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/transport.py（市内三层继承 / 酒店段 / 城际 booking / 工具入口）。

离线运行：重算时把 route.leg_km 打桩成「无真实路网」，走估算分支，不联网。
"""
import copy
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.registry import ToolError  # noqa: E402
from mcp.tools import recalc, route, transport  # noqa: E402


def base_plan():
    return {
        "destination": "泉州",
        "days_count": 2,
        "start_date": "2026-12-20",
        "local_transport": "公交",
        "hotel": {"name": "西街民宿", "lng": 118.58, "lat": 24.91, "price_per_night": 300},
        "summary": {"budget": 2000},
        "days": [
            {"index": 1, "date": "2026-12-20", "transportation": "",
             "attractions": [
                 {"name": "开元寺", "lng": 118.581, "lat": 24.912, "arrival": "09:00",
                  "time": "09:00", "visit_duration": 90, "ticket_price": 0},
                 {"name": "西街", "lng": 118.585, "lat": 24.915, "arrival": "11:00",
                  "time": "11:00", "visit_duration": 60, "ticket_price": 0},
             ], "meals": [], "notes": []},
            {"index": 2, "date": "2026-12-21", "transportation": "",
             "attractions": [
                 {"name": "洛阳桥", "lng": 118.65, "lat": 24.95, "arrival": "09:00",
                  "time": "09:00", "visit_duration": 90, "ticket_price": 0},
             ], "meals": [], "notes": []},
        ],
        "bookings": [],
    }


def no_route():
    """真实路网打桩：返回 None，重算走估算分支，测试完全离线。"""
    return mock.patch.object(route, "leg_km", return_value=None)


class SetModeTests(unittest.TestCase):
    def test_trip_default_sets_local_transport(self):
        plan = base_plan()
        plan, msg = transport.apply(plan, "set_mode", {"scope": "trip", "mode": "打车"})
        self.assertEqual(plan["local_transport"], "打车")
        self.assertIn("打车", msg)
        self.assertIn("整趟", msg)

    def test_trip_mode_requires_mode(self):
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "trip", "mode": ""})

    def test_day_override_and_other_days_untouched(self):
        plan = base_plan()
        plan, msg = transport.apply(plan, "set_mode", {"scope": "day", "day": 1, "mode": "打车"})
        self.assertEqual(plan["days"][0]["transportation"], "打车")
        self.assertEqual(plan["days"][1]["transportation"], "", "改 D1 不应顺手改 D2")
        self.assertIn("D1", msg)
        plan, msg = transport.apply(plan, "set_mode", {"scope": "day", "day": 1, "mode": ""})
        self.assertEqual(plan["days"][0]["transportation"], "", "空串恢复继承整趟")
        self.assertIn("跟随整趟", msg)

    def test_day_mode_same_as_trip_clears_override(self):
        plan = base_plan()
        transport.apply(plan, "set_mode", {"scope": "day", "day": 1, "mode": "打车"})
        plan["local_transport"] = "地铁"
        plan, msg = transport.apply(plan, "set_mode", {"scope": "day", "day": 1, "mode": "地铁"})
        self.assertEqual(plan["days"][0]["transportation"], "", "选回当前整趟模式等于恢复继承")

    def test_leg_override_by_destination_name(self):
        plan = base_plan()
        plan, msg = transport.apply(plan, "set_mode",
                                    {"scope": "leg", "day": 1, "to": "西街", "mode": "步行"})
        self.assertEqual(plan["days"][0]["attractions"][1].get("transit_manual"), "步行")
        self.assertIsNone(plan["days"][0]["attractions"][0].get("transit_manual"))
        self.assertIn("西街", msg)
        plan, _ = transport.apply(plan, "set_mode",
                                  {"scope": "leg", "day": 1, "to": "西街", "mode": ""})
        self.assertNotIn("transit_manual", plan["days"][0]["attractions"][1])

    def test_leg_missing_to_or_unknown_spot(self):
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "leg", "day": 1, "mode": "步行"})
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode",
                            {"scope": "leg", "day": 1, "to": "不存在", "mode": "步行"})

    def test_hotel_leg_override(self):
        plan = base_plan()
        with no_route():
            plan = recalc.recompute(plan)
        self.assertTrue(plan["days"][0].get("hotel_leg"), "有住宿坐标与点位时应生成酒店往返段")
        plan, msg = transport.apply(plan, "set_mode",
                                    {"scope": "hotel", "day": 1, "which": "in", "mode": "打车"})
        self.assertEqual(plan["days"][0]["hotel_mode"], "打车")
        self.assertIn("住宿往返", msg)
        plan, _ = transport.apply(plan, "set_mode",
                                  {"scope": "hotel", "day": 1, "which": "out", "mode": ""})
        self.assertNotIn("hotel_mode", plan["days"][0])

    def test_hotel_requires_existing_leg_and_which(self):
        plan = base_plan()
        with no_route():
            plan = recalc.recompute(plan)
        with self.assertRaises(ToolError):
            transport.apply(plan, "set_mode", {"scope": "hotel", "day": 1, "mode": "打车"})
        no_hotel = base_plan()
        no_hotel["hotel"] = {}
        with self.assertRaises(ToolError):
            transport.apply(no_hotel, "set_mode",
                            {"scope": "hotel", "day": 1, "which": "in", "mode": "打车"})

    def test_invalid_mode_scope_day_raise(self):
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "trip", "mode": "飞碟"})
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "galaxy", "mode": "打车"})
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "day", "day": 9, "mode": "打车"})
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "set_mode", {"scope": "day", "mode": "打车"})


class BookingTests(unittest.TestCase):
    def test_save_booking_new(self):
        plan = base_plan()
        plan, msg = transport.apply(plan, "save_booking", {
            "kind": "in", "mode": "高铁", "from": "广州南", "to": "泉州",
            "depart": "08:00", "arrive": "10:30", "price": 200, "code": "G1",
        })
        self.assertEqual(len(plan["bookings"]), 1)
        b = plan["bookings"][0]
        self.assertEqual(b["kind"], "in")
        self.assertEqual(b["status"], "todo")
        self.assertEqual(b["price"], 200)
        self.assertEqual(b["code"], "G1")
        self.assertEqual(b["day"], 1)
        self.assertTrue(b["id"])
        self.assertIn("已保存", msg)
        self.assertEqual(plan["travel"]["in"]["arrive"], "10:30", "in 段应镜像回 travel")

    def test_save_booking_update_existing(self):
        plan = base_plan()
        plan, _ = transport.apply(plan, "save_booking", {
            "kind": "out", "mode": "飞机", "from": "泉州", "to": "广州", "price": 560})
        bid = plan["bookings"][0]["id"]
        plan, msg = transport.apply(plan, "save_booking", {
            "booking_id": bid, "status": "confirmed", "price": 620, "confirm": "CN123"})
        self.assertEqual(len(plan["bookings"]), 1, "带 booking_id 是修改不是新增")
        b = plan["bookings"][0]
        self.assertEqual(b["status"], "confirmed")
        self.assertEqual(b["price"], 620)
        self.assertEqual(b["confirm"], "CN123")
        self.assertIn("已更新", msg)

    def test_save_booking_validation(self):
        plan = base_plan()
        with self.assertRaises(ToolError):
            transport.apply(plan, "save_booking", {"status": "paid"})
        with self.assertRaises(ToolError):
            transport.apply(plan, "save_booking", {"price": -5})
        with self.assertRaises(ToolError):
            transport.apply(plan, "save_booking", {"price": "abc"})
        with self.assertRaises(ToolError):
            transport.apply(plan, "save_booking", {"day": 9})
        with self.assertRaises(ToolError):
            transport.apply(plan, "save_booking", {"booking_id": "ghost", "status": "confirmed"})

    def test_delete_booking(self):
        plan = base_plan()
        plan, _ = transport.apply(plan, "save_booking", {"kind": "in", "mode": "高铁"})
        bid = plan["bookings"][0]["id"]
        plan, msg = transport.apply(plan, "delete_booking", {"booking_id": bid})
        self.assertEqual(plan["bookings"], [])
        self.assertIn("已删除", msg)
        with self.assertRaises(ToolError):
            transport.apply(plan, "delete_booking", {"booking_id": bid})

    def test_unknown_action_raises(self):
        with self.assertRaises(ToolError):
            transport.apply(base_plan(), "teleport", {})


class ToolAndRecalcTests(unittest.TestCase):
    def test_tool_entry_returns_wrapper_without_writing_db(self):
        plan = base_plan()
        with mock.patch.object(transport.db, "get_edit_scope",
                               return_value={"trip_id": 5, "user_id": 2}), \
                mock.patch.object(transport.db, "get_trip", return_value={"id": 5, "plan": plan}), \
                mock.patch.object(transport.db, "update_trip_plan",
                                  side_effect=AssertionError("工具不直接写库")), \
                no_route():
            out = transport.edit("tok", "set_mode", scope="trip", mode="地铁")
        self.assertEqual(out["section"], "transport")
        self.assertIn("地铁", out["message"])
        self.assertEqual(out["plan"]["local_transport"], "地铁")
        self.assertIn("summary", out["plan"])

    def test_tool_missing_token(self):
        with mock.patch.object(transport.db, "get_edit_scope", return_value=None):
            with self.assertRaises(ToolError):
                transport.edit("bad", "set_mode", scope="trip", mode="地铁")

    def test_tool_save_booking_then_recalc_constraint(self):
        plan = base_plan()
        with mock.patch.object(transport.db, "get_edit_scope",
                               return_value={"trip_id": 5, "user_id": 2}), \
                mock.patch.object(transport.db, "get_trip", return_value={"id": 5, "plan": plan}), \
                no_route():
            out = transport.edit("tok", "save_booking", kind="in", mode="高铁",
                                 depart="08:00", arrive="10:30", price=200,
                                 to="泉州", **{"from": "广州南"})
        fresh = out["plan"]
        self.assertEqual(fresh["days"][0]["start_at"], "11:00", "到达 10:30 + 30 分钟缓冲 = 11:00 起排")

    def test_recalc_uses_last_segment_arrival(self):
        plan = base_plan()
        plan["bookings"] = [{
            "id": "in1", "kind": "in", "day": 1, "mode": "高铁", "status": "confirmed",
            "segments": [
                {"from": "广州南", "to": "长沙南", "depart": "08:00", "arrive": "10:00"},
                {"from": "长沙南", "to": "泉州", "depart": "10:20", "arrive": "10:30"},
            ],
        }]
        with no_route():
            fresh = recalc.recompute(plan)
        self.assertEqual(fresh["days"][0]["start_at"], "11:00", "约束取末段到达时刻")

    def test_trip_mode_change_keeps_day_override(self):
        plan = base_plan()
        transport.apply(plan, "set_mode", {"scope": "day", "day": 1, "mode": "打车"})
        transport.apply(plan, "set_mode", {"scope": "trip", "mode": "地铁"})
        with no_route():
            fresh = recalc.recompute(plan)
        self.assertEqual(fresh["days"][0]["transportation"], "打车")
        self.assertEqual(fresh["days"][0]["mode"], "打车")
        self.assertEqual(fresh["days"][1]["transportation"], "")
        self.assertEqual(fresh["days"][1]["mode"], "地铁")

    def test_delete_booking_unbinds_cost_but_keeps_it(self):
        plan = base_plan()
        transport.apply(plan, "save_booking", {"kind": "in", "mode": "高铁", "price": 200})
        bid = plan["bookings"][0]["id"]
        plan["costs"] = {"items": [{
            "id": "c1", "amount": 200, "category": "交通", "title": "去程", "booking_id": bid, "day": 1}]}
        transport.apply(plan, "delete_booking", {"booking_id": bid})
        with no_route():
            fresh = recalc.recompute(plan)
        items = fresh["costs"]["items"]
        self.assertEqual(len(items), 1, "删预订只解绑，不删账")
        self.assertEqual(items[0]["booking_id"], "", "预订不存在了，关联应清空")

    def test_recacl_keeps_costs_and_lists(self):
        plan = base_plan()
        plan["costs"] = {"items": [{"id": "c1", "amount": 68, "category": "餐饮", "title": "午饭"}]}
        plan["lists"] = {"packing": [{"id": "p1", "text": "身份证"}], "todo": []}
        with no_route():
            fresh = recalc.recompute(copy.deepcopy(plan))
        self.assertEqual(len(fresh["costs"]["items"]), 1)
        self.assertEqual(fresh["lists"]["packing"][0]["text"], "身份证")
        self.assertIn("grand_total", fresh["summary"])
        self.assertIn("intercity_cost", fresh["summary"])


class LegListTests(unittest.TestCase):
    def plan_with_meals(self):
        plan = base_plan()
        plan["days"][0]["meals"] = [
            {"name": "阿芬卤面", "slot": "早餐", "time": "08:00",
             "lng": 118.582, "lat": 24.911, "seq": 0},
            {"name": "姜母鸭", "slot": "午餐", "time": "12:00",
             "lng": 118.586, "lat": 24.916, "seq": 2},
        ]
        plan["days"][0]["attractions"][0]["seq"] = 1
        plan["days"][0]["attractions"][1]["seq"] = 3
        with no_route():
            return recalc.recompute(plan)

    def test_legs_use_real_hotel_and_restaurant_names(self):
        plan = self.plan_with_meals()
        legs = plan["days"][0]["legs"]
        pairs = [(l["from"], l["to"]) for l in legs]
        self.assertEqual(pairs, [
            ("西街民宿", "阿芬卤面"),
            ("阿芬卤面", "开元寺"),
            ("开元寺", "姜母鸭"),
            ("姜母鸭", "西街"),
            ("西街", "西街民宿"),
        ])
        self.assertEqual(legs[0]["hotel"], "in")
        self.assertEqual(legs[-1]["hotel"], "out")
        self.assertEqual(legs[-1]["to"], "西街民宿")
        self.assertFalse(any(l["manual"] for l in legs))

    def test_meal_leg_override_only_changes_that_leg(self):
        plan = self.plan_with_meals()
        plan["days"][0]["meals"][1]["transit_manual"] = "打车"
        with no_route():
            fresh = recalc.recompute(plan)
        legs = fresh["days"][0]["legs"]
        to_meal = next(l for l in legs if l["to"] == "姜母鸭")
        self.assertTrue(to_meal["manual"])
        self.assertEqual(to_meal["mode"], "打车")
        others = [l for l in legs if l["to"] != "姜母鸭"]
        self.assertFalse(any(l["manual"] for l in others))

    def test_transport_tool_can_target_restaurant(self):
        plan = base_plan()
        plan["days"][0]["meals"] = [{"name": "阿芬卤面", "slot": "早餐", "time": "08:00",
                                     "lng": 118.582, "lat": 24.911, "seq": 0}]
        plan, msg = transport.apply(plan, "set_mode",
                                    {"scope": "leg", "day": 1, "to": "阿芬卤面", "mode": "步行"})
        self.assertEqual(plan["days"][0]["meals"][0].get("transit_manual"), "步行")
        self.assertIn("阿芬卤面", msg)


if __name__ == "__main__":
    unittest.main()
