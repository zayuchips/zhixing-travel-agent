# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/costs.py（费用簿归一化、汇总、增改删预算与工具入口）。

离线运行，不联网、不读写真实数据库；工具入口用 mock 模拟 edit_token。
"""
import copy
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.registry import ToolError  # noqa: E402
from mcp.tools import costs  # noqa: E402


def base_plan():
    return {
        "destination": "泉州",
        "days_count": 2,
        "summary": {"ticket_cost": 80, "hotel_cost": 520, "food_cost": 300,
                    "transport_cost": 40, "total_cost": 940, "budget": 1200},
        "days": [
            {"index": 1, "date": "2026-12-20", "attractions": [{"name": "开元寺"}], "meals": []},
            {"index": 2, "date": "2026-12-21", "attractions": [{"name": "西街"}], "meals": []},
        ],
        "bookings": [
            {"id": "in1", "kind": "in", "day": 1, "mode": "高铁", "status": "todo",
             "from": "广州南", "to": "泉州", "price": 200},
            {"id": "out1", "kind": "out", "day": 2, "mode": "飞机", "status": "cancelled",
             "from": "泉州", "to": "广州", "price": 560},
        ],
    }


class NormalizeTests(unittest.TestCase):
    def test_empty_plan_gets_canonical_structure(self):
        plan = {"days": [{"index": 1}]}
        out = costs.normalize(plan)
        self.assertEqual(out, {"items": []}, "没有费用数据时应补规范空结构")
        self.assertEqual(plan["costs"], {"items": []})

    def test_dirty_items_dropped_and_fields_clamped(self):
        plan = base_plan()
        plan["costs"] = {"items": [
            {"id": "x", "amount": -5, "category": "餐饮", "title": "负数"},
            {"id": "x", "amount": "abc", "category": "餐饮", "title": "非数字"},
            {"id": "x", "amount": 68, "category": "不存在", "title": "  ", "day": 9},
            {"id": "x", "amount": 10, "category": "餐饮", "title": "重复 id", "day": "2"},
            "not-a-dict",
        ]}
        out = costs.normalize(plan)
        items = out["items"]
        self.assertEqual(len(items), 2, "非法金额与脏条目应被丢弃，其余保留")
        other = [i for i in items if i["title"] == "其他"][0]
        self.assertEqual(other["category"], "其他", "未知分类归「其他」")
        self.assertEqual(other["title"], "其他", "空 title 默认用分类名")
        self.assertIsNone(other["day"], "越界的天归未指定")
        day2 = [i for i in items if i["title"] == "重复 id"][0]
        self.assertEqual(day2["day"], 2)
        self.assertEqual(len({i["id"] for i in items}), 2, "id 必须唯一")

    def test_ids_generated_when_missing(self):
        plan = base_plan()
        plan["costs"] = {"items": [{"amount": 10}, {"amount": 20}]}
        out = costs.normalize(plan)
        self.assertEqual([i["id"] for i in out["items"]], ["c1", "c2"])

    def test_sorted_by_day_then_id_null_last(self):
        plan = base_plan()
        plan["costs"] = {"items": [
            {"id": "c5", "amount": 1, "day": None},
            {"id": "c2", "amount": 1, "day": 2},
            {"id": "c1", "amount": 1, "day": 1},
            {"id": "c3", "amount": 1, "day": 2},
        ]}
        out = costs.normalize(plan)
        self.assertEqual([i["id"] for i in out["items"]], ["c1", "c2", "c3", "c5"],
                         "按天升序、未指定天最后、同天按 id 序号")

    def test_title_and_note_truncated(self):
        plan = base_plan()
        plan["costs"] = {"items": [{"amount": 1, "title": "长" * 80, "note": "注" * 200}]}
        item = costs.normalize(plan)["items"][0]
        self.assertEqual(len(item["title"]), 40)
        self.assertEqual(len(item["note"]), 140)


class AmountAndBudgetTests(unittest.TestCase):
    def test_invalid_amounts_rejected(self):
        for bad in (0, -1, "abc", None, "", 1000000, "1e9", True):
            with self.assertRaises(costs.CostError, msg="金额 %r 应被拒绝" % (bad,)):
                costs.parse_amount(bad)

    def test_add_and_update_and_delete(self):
        plan = base_plan()
        item = costs.add(plan, {"amount": 68, "category": "餐饮", "title": "姜母鸭午饭", "day": 2})
        self.assertEqual(item["amount"], 68.0)
        self.assertEqual(item["category"], "餐饮")
        self.assertEqual(item["day"], 2)
        costs.add(plan, {"amount": 12.5, "category": "交通", "title": "公交"})
        self.assertEqual(len(plan["costs"]["items"]), 2)

        updated = costs.update(plan, item["id"], {"amount": 88.8, "title": "晚饭", "day": 1})
        self.assertEqual(updated["amount"], 88.8, "金额保留两位小数")
        self.assertEqual(updated["title"], "晚饭")
        self.assertEqual(updated["day"], 1)

        removed = costs.delete(plan, item["id"])
        self.assertEqual(removed["id"], item["id"])
        self.assertEqual(len(plan["costs"]["items"]), 1)

        with self.assertRaises(costs.CostError):
            costs.delete(plan, "c999")

    def test_add_default_category_and_title(self):
        plan = base_plan()
        item = costs.add(plan, {"amount": 20, "category": "不认识的分类"})
        self.assertEqual(item["category"], "其他", "未知分类归其他")
        self.assertEqual(item["title"], "其他", "空标题用分类名")
        item2 = costs.add(plan, {"amount": 20})
        self.assertEqual(item2["category"], "餐饮", "缺省分类为餐饮")

    def test_add_rejects_bad_day(self):
        plan = base_plan()
        with self.assertRaises(costs.CostError):
            costs.add(plan, {"amount": 10, "day": 9})

    def test_set_budget_and_clear(self):
        plan = base_plan()
        # 预计 = 940 + 未取消城际 200 = 1140
        costs.set_budget(plan, 1000)
        self.assertEqual(plan["summary"]["budget"], 1000)
        self.assertFalse(plan["summary"]["budget_ok"], "预算 1000 低于含城际的 1140，应判超支")
        costs.set_budget(plan, 1200)
        self.assertTrue(plan["summary"]["budget_ok"])
        costs.set_budget(plan, None)
        self.assertNotIn("budget", plan["summary"], "清空预算应移除 budget")
        self.assertNotIn("budget_ok", plan["summary"], "清空预算应移除 budget_ok")

    def test_set_budget_rejects_negative_and_text(self):
        plan = base_plan()
        for bad in (-1, "abc", "12x"):
            with self.assertRaises(costs.CostError):
                costs.set_budget(plan, bad)


class SummarizeTests(unittest.TestCase):
    def test_planned_includes_intercity_excluding_cancelled(self):
        plan = base_plan()
        s = costs.summarize(plan)
        self.assertEqual(s["planned"]["intercity"], 200, "已取消的 560 元不计入城际")
        self.assertEqual(s["planned"]["transport_local"], 40)
        self.assertEqual(s["planned"]["transport"], 240)
        self.assertEqual(s["planned"]["total"], 1140, "80+520+300+40+200")

    def test_actual_by_category_by_day_rows_and_remaining(self):
        plan = base_plan()
        costs.add(plan, {"amount": 68, "category": "餐饮", "title": "午饭", "day": 2})
        costs.add(plan, {"amount": 58, "category": "门票", "title": "开元寺", "day": None})
        s = costs.summarize(plan)
        self.assertEqual(s["actual"]["total"], 126)
        self.assertEqual(s["actual"]["count"], 2)
        self.assertEqual(s["actual"]["by_category"]["餐饮"], 68)
        self.assertEqual(s["actual"]["by_category"]["门票"], 58)
        self.assertEqual(s["actual"]["by_category"]["交通"], 0, "没有记账的分类应为 0")
        self.assertEqual(s["actual"]["by_day"]["2"], 68)
        self.assertEqual(s["actual"]["by_day"]["none"], 58)
        self.assertEqual(s["remaining"], 1200 - 126)
        rows = {r["category"]: r for r in s["rows"]}
        self.assertEqual([r["category"] for r in s["rows"]],
                         ["门票", "住宿", "餐饮", "交通", "购物", "其他"])
        self.assertEqual(rows["门票"]["diff"], 80 - 58)
        self.assertIsNone(rows["购物"]["planned"], "购物/其他没有预计口径")
        self.assertIsNone(rows["购物"]["diff"])
        self.assertIn("base_amount", s["actual"]["items"][0], "汇总项附折合人民币")

    def test_over_and_progress(self):
        plan = base_plan()
        costs.add(plan, {"amount": 1500, "category": "购物", "title": "大采购"})
        s = costs.summarize(plan)
        self.assertEqual(s["over"]["actual"], 300)
        self.assertEqual(s["over"]["planned"], 0, "预计 1140 低于预算 1200，不超")
        self.assertEqual(s["pct"]["actual"], 125.0)


class BookingLinkTests(unittest.TestCase):
    def test_booking_id_kept_only_for_existing_and_unique(self):
        plan = base_plan()
        plan["costs"] = {"items": [
            {"id": "c1", "amount": 200, "category": "交通", "booking_id": "in1", "day": 1},
            {"id": "c2", "amount": 200, "category": "交通", "booking_id": "in1", "day": 1},
            {"id": "c3", "amount": 50, "category": "交通", "booking_id": "ghost", "day": 2},
        ]}
        out = costs.normalize(plan)
        by_id = {i["id"]: i for i in out["items"]}
        self.assertEqual(by_id["c1"]["booking_id"], "in1", "存在的预订保留关联")
        self.assertEqual(by_id["c2"]["booking_id"], "", "同一个预订只保留第一条关联")
        self.assertEqual(by_id["c3"]["booking_id"], "", "指向不存在的预订要清空")
        self.assertEqual(len(out["items"]), 3, "清空关联不删账目")

    def test_add_with_booking_id_and_duplicate_guard(self):
        plan = base_plan()
        item = costs.add(plan, {"amount": 200, "category": "交通", "booking_id": "in1"})
        self.assertEqual(item["booking_id"], "in1")
        with self.assertRaises(costs.CostError):
            costs.add(plan, {"amount": 200, "category": "交通", "booking_id": "in1"})
        with self.assertRaises(costs.CostError):
            costs.add(plan, {"amount": 10, "booking_id": "nope"})


class ToolEntryTests(unittest.TestCase):
    def _scope_patches(self, plan):
        return (
            mock.patch.object(costs.db, "get_edit_scope", return_value={"trip_id": 7, "user_id": 1}),
            mock.patch.object(costs.db, "get_trip", return_value={"id": 7, "plan": plan}),
        )

    def test_edit_add_returns_wrapper_and_does_not_write_db(self):
        plan = base_plan()
        p1, p2 = self._scope_patches(plan)
        with p1, p2:
            with mock.patch.object(costs.db, "update_trip_plan", side_effect=AssertionError("工具不应直接写库")):
                out = costs.edit("tok", "add", amount=68, category="餐饮", title="午饭", day=1)
        self.assertEqual(out["section"], "costs")
        self.assertIn("已记一笔", out["message"])
        self.assertIn("68", out["message"])
        self.assertEqual(len(out["plan"]["costs"]["items"]), 1)
        self.assertEqual(out["costs"]["actual"]["total"], 68.0)

    def test_edit_missing_token_raises(self):
        with mock.patch.object(costs.db, "get_edit_scope", return_value=None):
            with self.assertRaises(ToolError):
                costs.edit("bad", "add", amount=10)

    def test_edit_requires_amount_for_add(self):
        plan = base_plan()
        p1, p2 = self._scope_patches(plan)
        with p1, p2:
            with self.assertRaises(ToolError):
                costs.edit("tok", "add", title="没说钱")

    def test_edit_set_budget_and_delete(self):
        plan = base_plan()
        costs.add(plan, {"amount": 30, "category": "餐饮", "title": "咖啡"})
        p1, p2 = self._scope_patches(plan)
        with p1, p2:
            out = costs.edit("tok", "set_budget", budget=900)
            self.assertIn("900", out["message"])
            self.assertFalse(out["plan"]["summary"]["budget_ok"])
            cid = out["plan"]["costs"]["items"][0]["id"]
            deleted = costs.edit("tok", "delete", id=cid)
            self.assertIn("已删除", deleted["message"])
            self.assertEqual(deleted["plan"]["costs"]["items"], [])


class FxCostsTests(unittest.TestCase):
    def test_old_data_normalized_to_cny_fixed(self):
        plan = base_plan()
        plan["costs"] = {"items": [{"id": "c1", "amount": 68, "category": "餐饮", "title": "午饭"}]}
        item = costs.normalize(plan)["items"][0]
        self.assertEqual(item["currency"], "CNY")
        self.assertEqual(item["rate"], 1.0)
        self.assertEqual(item["rate_source"], "fixed")
        self.assertEqual(item["rate_at"], "")

    def test_foreign_base_amount_and_summary_folding(self):
        plan = base_plan()
        usd = costs.add(plan, {"amount": 25, "category": "餐饮", "title": "晚饭",
                               "currency": "USD", "rate": 7.12})
        self.assertEqual(usd["currency"], "USD")
        self.assertEqual(usd["rate"], 7.12)
        self.assertEqual(usd["rate_source"], "manual", "用户手填汇率来源标 manual")
        jpy = costs.add(plan, {"amount": 1000, "category": "交通", "title": "地铁",
                               "currency": "JPY", "rate": 0.0482, "rate_source": "frankfurter",
                               "rate_at": "2026-12-16"})
        self.assertEqual(jpy["rate_source"], "frankfurter")
        self.assertEqual(jpy["rate_at"], "2026-12-16")
        s = costs.summarize(plan)
        self.assertEqual(s["actual"]["items"][0]["base_amount"], 178.0, "25 × 7.12 = 178")
        self.assertEqual(s["actual"]["items"][1]["base_amount"], 48.2, "1000 × 0.0482 = 48.2")
        self.assertEqual(s["actual"]["total"], 226.2)
        self.assertEqual(s["actual"]["by_category"]["餐饮"], 178.0)
        self.assertEqual(s["actual"]["by_category"]["交通"], 48.2)

    def test_cny_forces_rate_one_and_fixed(self):
        plan = base_plan()
        item = costs.add(plan, {"amount": 20, "currency": "CNY", "rate": 7.12,
                                "rate_source": "frankfurter", "rate_at": "2026-12-16"})
        self.assertEqual(item["rate"], 1.0, "CNY 忽略传入汇率")
        self.assertEqual(item["rate_source"], "fixed")
        self.assertEqual(item["rate_at"], "")

    def test_dirty_foreign_items_dropped(self):
        plan = base_plan()
        plan["costs"] = {"items": [
            {"id": "c1", "amount": 10, "currency": "USD"},                       # 缺汇率
            {"id": "c2", "amount": 10, "currency": "EUR", "rate": -1},           # 非法汇率
            {"id": "c3", "amount": 10, "currency": "GBP", "rate": 200000},       # 超范围
            {"id": "c4", "amount": 10, "currency": "XYZ", "rate": 1},            # 非法币种
            {"id": "c5", "amount": 10, "currency": "HKD", "rate": 0.92},         # 合法
        ]}
        out = costs.normalize(plan)["items"]
        self.assertEqual(len(out), 1, "非法外币条目归一化时丢弃")
        self.assertEqual(out[0]["id"], "c5")
        self.assertEqual(out[0]["rate"], 0.92)

    def test_frozen_rate_and_update_rules(self):
        plan = base_plan()
        it = costs.add(plan, {"amount": 20, "currency": "USD", "rate": 7.12})
        # 只改金额：冻结汇率不变
        costs.update(plan, it["id"], {"amount": 30})
        got = [x for x in plan["costs"]["items"] if x["id"] == it["id"]][0]
        self.assertEqual(got["rate"], 7.12, "只改金额不动已冻结汇率")
        self.assertEqual(got["rate_source"], "manual")
        self.assertEqual(costs.summarize(plan)["actual"]["total"], 213.6, "30 × 7.12")
        # 显式改汇率：来源自动变 manual
        costs.update(plan, it["id"], {"rate": 7.2, "rate_source": "frankfurter"})
        got = [x for x in plan["costs"]["items"] if x["id"] == it["id"]][0]
        self.assertEqual(got["rate"], 7.2)
        self.assertEqual(got["rate_source"], "frankfurter")
        costs.update(plan, it["id"], {"rate": 7.3})
        got = [x for x in plan["costs"]["items"] if x["id"] == it["id"]][0]
        self.assertEqual(got["rate_source"], "manual", "改汇率后来源自动变 manual")
        # 改回 CNY：强制 1/fixed
        costs.update(plan, it["id"], {"currency": "CNY"})
        got = [x for x in plan["costs"]["items"] if x["id"] == it["id"]][0]
        self.assertEqual((got["currency"], got["rate"], got["rate_source"]), ("CNY", 1.0, "fixed"))
        # 切到外币但不给汇率：拒绝
        with self.assertRaises(costs.CostError):
            costs.update(plan, it["id"], {"currency": "USD"})

    def test_validate_currency(self):
        with self.assertRaises(costs.CostError):
            costs.validate_currency({"currency": "USD"})
        with self.assertRaises(costs.CostError):
            costs.validate_currency({"currency": "USD", "rate": 0})
        with self.assertRaises(costs.CostError):
            costs.validate_currency({"currency": "USD", "rate": 100001})
        with self.assertRaises(costs.CostError):
            costs.validate_currency({"currency": "ABC", "rate": 1})
        self.assertEqual(costs.validate_currency({"currency": "CNY", "rate": 999}),
                         ("CNY", 1.0, "fixed", ""))
        self.assertEqual(costs.validate_currency({"currency": "USD", "rate": 7.1234567}),
                         ("USD", 7.123457, "manual", ""))

    def test_tool_add_foreign_fetches_rate(self):
        plan = base_plan()
        p1, p2 = ToolEntryTests._scope_patches(None, plan)
        with p1, p2, mock.patch.object(costs.fx, "rate_to_cny",
                                       return_value={"rate": 7.12, "source": "frankfurter",
                                                     "at": "2026-12-16"}) as m:
            out = costs.edit("tok", "add", amount=25, category="餐饮", title="晚饭",
                             currency="USD")
        self.assertEqual(m.call_count, 1, "外币未传汇率时工具应自动取汇率")
        item = out["plan"]["costs"]["items"][0]
        self.assertEqual(item["currency"], "USD")
        self.assertEqual(item["rate"], 7.12)
        self.assertEqual(item["rate_source"], "frankfurter")
        self.assertIn("≈ ¥178", out["message"])
        self.assertIn("Frankfurter", out["message"])
        self.assertEqual(out["costs"]["actual"]["total"], 178.0)

    def test_tool_foreign_fetch_failure_asks_user(self):
        plan = base_plan()
        p1, p2 = ToolEntryTests._scope_patches(None, plan)
        with p1, p2, mock.patch.object(costs.fx, "rate_to_cny",
                                       side_effect=costs.fx.FxError("汇率没取到：timeout。可以手动填写汇率")):
            with self.assertRaises(ToolError) as ctx:
                costs.edit("tok", "add", amount=25, currency="USD")
        self.assertIn("汇率没取到", str(ctx.exception))
        self.assertIn("1 USD", str(ctx.exception), "报错要引导模型问用户汇率")

    def test_tool_user_provided_rate_stays_manual(self):
        plan = base_plan()
        p1, p2 = ToolEntryTests._scope_patches(None, plan)
        with p1, p2, mock.patch.object(costs.fx, "rate_to_cny",
                                       side_effect=AssertionError("用户已给汇率不应再联网")):
            out = costs.edit("tok", "add", amount=100, currency="HKD", rate=0.92)
        item = out["plan"]["costs"]["items"][0]
        self.assertEqual(item["rate_source"], "manual")
        self.assertEqual(out["costs"]["actual"]["total"], 92.0)


if __name__ == "__main__":
    unittest.main()
