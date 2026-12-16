# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/sortday.py（最近邻 + 2-opt、锚点、锁定槽位、阈值、工具入口）。

离线运行，不联网、不读写真实数据库。
"""
import copy
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.registry import ToolError  # noqa: E402
from mcp.tools import sortday  # noqa: E402


def _plan(spots, hotel=None, meals=None, notes=None):
    day = {"index": 1, "date": "2026-12-20",
           "attractions": [dict(s) for s in spots], "meals": [], "notes": []}
    if meals:
        day["meals"] = [dict(m) for m in meals]
    if notes:
        day["notes"] = [dict(n) for n in notes]
    return {"destination": "泉州", "days_count": 1, "days": [day], "hotel": hotel or {},
            "summary": {"budget": 1000}}


def _spots(specs):
    """specs: [(name, lng, lat, extra?)]"""
    out = []
    for sp in specs:
        item = {"name": sp[0], "lng": sp[1], "lat": sp[2], "arrival": "09:00",
                "time": "09:00", "visit_duration": 60, "ticket_price": 0}
        if len(sp) > 3:
            item.update(sp[3])
        out.append(item)
    return out


class OptimizeOrderTests(unittest.TestCase):
    def test_open_path_shortens(self):
        # 矩形四角（0.1°≈11.1km），按 0→1→2→3 是一条明显的折返路线
        pts = [(0, 0), (0.1, 0), (0.1, 0.01), (0, 0.01)]
        order = sortday.optimize_order(pts)
        self.assertEqual(order[0], 0, "无锚点时从第一个点起步")
        original = sortday._path_cost([0, 1, 2, 3], pts, None)
        got = sortday._path_cost(order, pts, None)
        self.assertLess(got, original, "优化后总长应短于原始顺序")
        self.assertEqual(order, [0, 3, 2, 1])

    def test_anchor_picks_nearest_first_and_returns(self):
        anchor = (0, 0)
        pts = [(0.1, 0), (0.01, 0), (0.02, 0)]
        order = sortday.optimize_order(pts, anchor)
        self.assertEqual(order[0], 1, "闭环应从离住处最近的点开始")
        original = sortday._path_cost([0, 1, 2], pts, anchor)
        got = sortday._path_cost(order, pts, anchor)
        self.assertLess(got, original)
        self.assertEqual(order, [1, 2, 0])

    def test_two_opt_resolves_crossing(self):
        # 十字交叉：A(0,0) D(0.1,0.1) B(0,0.1) C(0.1,0)
        pts = [(0, 0), (0.1, 0.1), (0, 0.1), (0.1, 0)]
        anchor = (-0.01, -0.01)
        order = sortday.optimize_order(pts, anchor)
        original = sortday._path_cost([0, 1, 2, 3], pts, anchor)
        cost = sortday._path_cost(order, pts, anchor)
        self.assertLess(cost, original, "2-opt 应解开交叉并缩短总长")
        self.assertEqual(order[0], 0)
        self.assertNotEqual(order, [0, 1, 2, 3])


class SortDayTests(unittest.TestCase):
    def test_improves_and_reports_before_after(self):
        plan = _plan(_spots([("远点", 0.1, 0), ("近一", 0.01, 0), ("近二", 0.02, 0)]),
                     hotel={"name": "住处", "lng": 0, "lat": 0})
        original = copy.deepcopy(plan)
        res = sortday.sort_day(plan, 1)
        self.assertTrue(res["changed"])
        self.assertGreater(res["saved_km"], 0)
        names = [a["name"] for a in res["plan"]["days"][0]["attractions"]]
        self.assertEqual(names[0], "近一", "离住处最近的先走")
        self.assertEqual(res["before"], ["远点", "近一", "近二"])
        self.assertEqual(res["after"], names)
        self.assertIn("直线距离少约", res["message"])
        self.assertEqual(plan, original, "不修改输入 plan")

    def test_locked_spot_keeps_original_slot(self):
        spots = _spots([("锁定点", 0.05, 0, {"order_locked": True}),
                        ("远点", 0.1, 0), ("近一", 0.01, 0), ("近二", 0.02, 0)])
        plan = _plan(spots)
        res = sortday.sort_day(plan, 1)
        self.assertTrue(res["changed"])
        after = res["plan"]["days"][0]["attractions"]
        self.assertEqual(after[0]["name"], "锁定点", "锁定景点留在原顺序槽位")
        self.assertEqual(set(a["name"] for a in after[1:]), {"远点", "近一", "近二"})
        self.assertEqual(res["before"], ["远点", "近一", "近二"], "锁定项不进 before/after")
        self.assertEqual(res["after"], [a["name"] for a in after[1:]])

    def test_meal_and_note_slots_untouched(self):
        spots = _spots([("远点", 0.1, 0), ("近一", 0.01, 0), ("近二", 0.02, 0)])
        for i, sp in enumerate(spots):
            sp["seq"] = i * 2           # 0, 2, 4
        meals = [{"name": "午饭", "time": "12:00", "seq": 1, "cost": 50}]
        notes = [{"text": "记得带现金", "seq": 3}]
        plan = _plan(spots, meals=meals, notes=notes)
        res = sortday.sort_day(plan, 1)
        self.assertTrue(res["changed"])
        day = res["plan"]["days"][0]
        self.assertEqual(day["meals"][0]["name"], "午饭")
        self.assertEqual(day["meals"][0]["seq"], 1, "三餐槽位不动")
        self.assertEqual(day["notes"][0]["text"], "记得带现金")
        self.assertEqual(day["notes"][0]["seq"], 3, "备注槽位不动")
        seqs = sorted([a["seq"] for a in day["attractions"]])
        self.assertEqual(seqs, [0, 2, 4], "景点仍占原来的景点槽位")

    def test_already_sorted_returns_unchanged_copy(self):
        plan = _plan(_spots([("近一", 0.01, 0), ("近二", 0.02, 0), ("远点", 0.1, 0)]),
                     hotel={"name": "住处", "lng": 0, "lat": 0})
        snapshot = copy.deepcopy(plan)
        res = sortday.sort_day(plan, 1)
        self.assertFalse(res["changed"])
        self.assertEqual(res["saved_km"], 0)
        self.assertEqual(plan, snapshot, "不修改输入 plan")
        self.assertEqual([a["name"] for a in res["plan"]["days"][0]["attractions"]],
                         ["近一", "近二", "远点"])
        self.assertIn("已经比较顺路", res["message"])

    def test_fewer_than_two_movable(self):
        plan = _plan(_spots([("唯一", 0.01, 0),
                             ("锁住的", 0.05, 0, {"order_locked": True})]))
        res = sortday.sort_day(plan, 1)
        self.assertFalse(res["changed"])
        self.assertIn("至少需要 2 个", res["message"])

    def test_invalid_day_raises(self):
        plan = _plan(_spots([("A", 0.01, 0), ("B", 0.02, 0)]))
        with self.assertRaises(sortday.SortError):
            sortday.sort_day(plan, 9)
        with self.assertRaises(sortday.SortError):
            sortday.sort_day(plan, "x")

    def test_skipped_spot_not_moved(self):
        spots = _spots([("跳过点", 0, 0, {"skipped": True}),
                        ("远点", 0.1, 0), ("近一", 0.01, 0), ("近二", 0.02, 0)])
        plan = _plan(spots)
        res = sortday.sort_day(plan, 1)
        self.assertTrue(res["changed"])
        after = res["plan"]["days"][0]["attractions"]
        self.assertEqual(after[0]["name"], "跳过点", "skipped 点位不挪动")


class ToolEntryTests(unittest.TestCase):
    def test_tool_returns_plan_with_note(self):
        plan = _plan(_spots([("远点", 0.1, 0), ("近一", 0.01, 0), ("近二", 0.02, 0)]))
        with mock.patch.object(sortday.db, "get_edit_scope",
                               return_value={"trip_id": 4, "user_id": 1}), \
                mock.patch.object(sortday.db, "get_trip", return_value={"id": 4, "plan": plan}), \
                mock.patch.object(sortday, "recompute", side_effect=lambda p: p):
            out = sortday.sort_day_tool("tok", day=1)
        self.assertTrue(out.get("sort_changed"))
        self.assertIn("revise_note", out)
        self.assertEqual([a["name"] for a in out["days"][0]["attractions"]],
                         ["远点", "近二", "近一"])

    def test_tool_missing_token(self):
        with mock.patch.object(sortday.db, "get_edit_scope", return_value=None):
            with self.assertRaises(ToolError):
                sortday.sort_day_tool("bad", day=1)


if __name__ == "__main__":
    unittest.main()
