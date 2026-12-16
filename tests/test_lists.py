# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/lists.py（清单归一化、生成规则、合并去重、增删勾选与工具入口）。

离线运行，不联网、不读写真实数据库；工具入口用 mock 模拟 edit_token。
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.registry import ToolError  # noqa: E402
from mcp.tools import lists  # noqa: E402


def base_plan():
    return {
        "destination": "泉州",
        "days_count": 2,
        "start_date": "2026-12-20",
        "interests": ["古建筑"],
        "hotel": {"name": "西街民宿", "confirm": ""},
        "days": [
            {"index": 1, "date": "2026-12-20", "weather": "小雨", "rain_prob": 80, "tmin": 8, "tmax": 15},
            {"index": 2, "date": "2026-12-21", "weather": "晴", "rain_prob": 10, "tmin": 12, "tmax": 22},
        ],
        "bookings": [
            {"id": "in1", "kind": "in", "door": 1, "mode": "高铁", "status": "todo",
             "from": "广州南", "to": "泉州", "price": 200},
            {"id": "out1", "kind": "out", "mode": "飞机", "status": "confirmed",
             "from": "泉州", "to": "广州", "price": 560, "confirm": "ABC123"},
        ],
    }


def texts(cands):
    return [c["text"] for c in cands]


class NormalizeTests(unittest.TestCase):
    def test_empty_plan_gets_both_kinds(self):
        plan = {"days": [{"index": 1}]}
        out = lists.normalize(plan)
        self.assertEqual(out, {"packing": [], "todo": [], "bags": []})
        self.assertEqual(plan["lists"], {"packing": [], "todo": [], "bags": []})

    def test_dirty_items_dropped_truncated_and_deduped(self):
        plan = {"days": [{"index": 1}]}
        plan["lists"] = {
            "packing": [
                {"text": "  "}, {"text": None},
                {"text": "身份证", "cat": "证件"},
                {"text": "身份证", "cat": "衣物"},
                {"text": "超长条目" * 30, "cat": "不认识的分类", "qty": 999},
                {"text": "数量零", "qty": 0},
            ],
            "todo": "not-a-list",
        }
        out = lists.normalize(plan)
        packing = out["packing"]
        self.assertEqual(len(packing), 3, "空文本丢弃、同名去重")
        self.assertEqual(packing[0]["text"], "身份证")
        self.assertEqual(packing[1]["text"][:4], "超长条目")
        self.assertEqual(len(packing[1]["text"]), 60)
        self.assertEqual(packing[1]["cat"], "其他")
        self.assertEqual(packing[1]["qty"], 99)
        self.assertEqual(packing[2]["qty"], 1)
        self.assertEqual(out["todo"], [])

    def test_ids_unique_and_kept(self):
        plan = {"days": [{"index": 1}], "lists": {"packing": [
            {"id": "p9", "text": "甲"}, {"id": "p9", "text": "乙"}, {"text": "丙"}]}}
        out = lists.normalize(plan)
        ids = [x["id"] for x in out["packing"]]
        self.assertEqual(len(set(ids)), 3, "重复 id 要被重新分配")
        self.assertEqual(ids[0], "p9", "已有的合法 id 保留")
        self.assertTrue(all(x.startswith("p") for x in ids))

    def test_per_kind_limit_100(self):
        plan = {"days": [{"index": 1}],
                "lists": {"packing": [{"text": "物品%d" % i} for i in range(120)]}}
        out = lists.normalize(plan)
        self.assertEqual(len(out["packing"]), 100)


class SuggestTests(unittest.TestCase):
    def test_packing_base_items(self):
        cands = lists.suggest(base_plan(), "packing")
        got = texts(cands)
        for item in ("身份证", "手机充电器", "充电宝", "牙刷牙膏", "常用药", "换洗衣物（1–2 套）"):
            self.assertIn(item, got)

    def test_packing_clothes_by_days(self):
        plan = base_plan()
        plan["days_count"] = 4
        self.assertIn("换洗衣物（3 套）", texts(lists.suggest(plan, "packing")))

    def test_rain_triggers_umbrella(self):
        got = texts(lists.suggest(base_plan(), "packing"))
        self.assertIn("雨伞或雨衣", got)
        self.assertIn("防水鞋套", got)
        cands = lists.suggest(base_plan(), "packing")
        umbrella = [c for c in cands if c["text"] == "雨伞或雨衣"][0]
        self.assertEqual(umbrella["note"], "行程有雨天")
        self.assertTrue(umbrella["auto"])

    def test_cold_and_hot_triggers(self):
        got = texts(lists.suggest(base_plan(), "packing"))
        self.assertIn("保暖外套", got, "tmin=8℃ 应生成保暖外套")
        plan = base_plan()
        plan["days"] = [{"index": 1, "weather": "晴", "rain_prob": 0, "tmin": 25, "tmax": 33}]
        self.assertIn("遮阳帽", texts(lists.suggest(plan, "packing")))
        self.assertNotIn("雨伞或雨衣", texts(lists.suggest(plan, "packing")))

    def test_snow_triggers_boots(self):
        plan = base_plan()
        plan["days"] = [{"index": 1, "weather": "小雪", "rain_prob": 0, "tmin": 0, "tmax": 3}]
        got = texts(lists.suggest(plan, "packing"))
        self.assertIn("防滑雪地靴", got)
        self.assertIn("手套围巾", got)

    def test_scene_tags_and_interests(self):
        cands = lists.suggest(base_plan(), "packing", {"tags": ["海边", "商务"]})
        got = texts(cands)
        for item in ("泳衣", "拖鞋", "笔记本电脑", "正装 / 衬衫", "名片", "充电器"):
            self.assertIn(item, got)
        got_hike = texts(lists.suggest(base_plan(), "packing", {"tags": ["爬山"]}))
        self.assertIn("登山杖", got_hike)
        self.assertIn("舒适运动鞋", got_hike)
        got_kids = texts(lists.suggest(base_plan(), "packing", {"tags": ["亲子"]}))
        self.assertIn("儿童证件", got_kids)
        self.assertIn("儿童常用药", got_kids)

    def test_todo_from_bookings_hotel_and_weather(self):
        plan = base_plan()
        plan["hotel"] = {"name": "", "confirm": ""}
        got = texts(lists.suggest(plan, "todo"))
        self.assertIn("核对身份证与车票/机票信息", got)
        self.assertIn("把行程发给同行人", got)
        self.assertIn("预订去程高铁：广州南 → 泉州", got, "未订的去程生成预订待办")
        self.assertIn("保存返程确认号：ABC123", got, "已确认且有确认号生成保存待办")
        self.assertFalse(any(t.startswith("预订返程") for t in got), "已确认的返程不再提示预订")
        self.assertIn("预订住宿", got, "没有住宿名称时提示预订住宿")
        self.assertIn("出发前 1 天再看一次天气，调整雨具和衣物", got)

    def test_todo_confirmed_without_confirm_and_hotel_confirm(self):
        plan = base_plan()
        plan["bookings"] = [{"id": "x", "kind": "in", "mode": "高铁", "status": "confirmed",
                             "from": "A", "to": "B", "confirm": ""}]
        plan["hotel"] = {"name": "民宿", "confirm": ""}
        got = texts(lists.suggest(plan, "todo"))
        self.assertFalse(any(t.startswith("保存去程确认号") for t in got), "没有确认号不生成保存待办")
        self.assertIn("确认住宿订单", got)

    def test_todo_cancelled_and_missing_route(self):
        plan = base_plan()
        plan["bookings"] = [
            {"id": "x", "kind": "in", "mode": "高铁", "status": "cancelled", "from": "A", "to": "B"},
            {"id": "y", "kind": "out", "mode": "飞机", "status": "todo", "from": "", "to": ""},
            {"id": "z", "kind": "in", "mode": "高铁", "status": "todo", "from": "广州", "to": "泉州"},
        ]
        got = texts(lists.suggest(plan, "todo"))
        self.assertEqual(got.count("确认交通票务"), 1, "缺起讫的未订段写成确认交通票务")
        self.assertFalse(any("cancelled" in t for t in got))
        self.assertTrue(any("广州 → 泉州" in t for t in got))


class MergeTests(unittest.TestCase):
    def test_merge_dedupes_and_sets_auto_and_assignee(self):
        plan = base_plan()
        cands = lists.suggest(plan, "packing")
        added, skipped = lists.merge(plan, "packing", cands, travelers=["小王"])
        self.assertEqual(added, len(cands))
        self.assertEqual(skipped, 0)
        first = plan["lists"]["packing"][0]
        self.assertTrue(first["auto"])
        self.assertFalse(first["done"])
        self.assertEqual(first["assignee"], "小王", "只有一位同行人时指派给他")
        added2, skipped2 = lists.merge(plan, "packing", cands, travelers=["小王"])
        self.assertEqual(added2, 0, "重复生成不新增")
        self.assertEqual(skipped2, len(cands))

    def test_merge_preserves_done_and_assignee(self):
        plan = base_plan()
        lists.merge(plan, "packing", lists.suggest(plan, "packing"))
        plan["lists"]["packing"][0]["done"] = True
        plan["lists"]["packing"][0]["assignee"] = "小王"
        lists.merge(plan, "packing", lists.suggest(plan, "packing"))
        first = plan["lists"]["packing"][0]
        self.assertTrue(first["done"], "重新生成保留已勾选状态")
        self.assertEqual(first["assignee"], "小王", "重新生成保留负责人")
        self.assertEqual(len({x["text"] for x in plan["lists"]["packing"]}),
                         len(plan["lists"]["packing"]))

    def test_merge_multiple_travelers_leaves_assignee_empty(self):
        plan = base_plan()
        lists.merge(plan, "packing", lists.suggest(plan, "packing")[:2], travelers=["甲", "乙"])
        self.assertEqual(plan["lists"]["packing"][0]["assignee"], "")

    def test_max_100_items(self):
        plan = base_plan()
        items = [{"text": "物品%d" % i, "cat": "其他"} for i in range(120)]
        added, skipped = lists.merge(plan, "packing", items)
        self.assertEqual(added, 100)
        self.assertEqual(skipped, 20)


class ItemActionTests(unittest.TestCase):
    def test_add_item_and_duplicate(self):
        plan = base_plan()
        item = lists.add_item(plan, "packing", "护照", "证件", qty=2)
        self.assertEqual(item["text"], "护照")
        self.assertEqual(item["qty"], 2)
        self.assertTrue(item["id"].startswith("p"))
        with self.assertRaises(ValueError):
            lists.add_item(plan, "packing", " 护照 ")

    def test_set_done_and_clear_done(self):
        plan = base_plan()
        lists.add_item(plan, "packing", "身份证")
        lists.add_item(plan, "packing", "充电器")
        hit, misses = lists.set_done(plan, "packing", True, texts=["身份证"])
        self.assertEqual(len(hit), 1)
        self.assertEqual(misses, [])
        self.assertEqual(lists.summarize(plan)["packing"]["done"], 1)
        hit2, misses2 = lists.set_done(plan, "packing", False, texts=["身份证"], ids=["不存在"])
        self.assertEqual(hit2[0]["done"], False)
        self.assertEqual(misses2, ["不存在"])
        removed = lists.clear_done(plan, "packing")
        self.assertEqual(removed, 0, "没有已完成项时不删")
        lists.set_done(plan, "packing", True, texts=["身份证"])
        self.assertEqual(lists.clear_done(plan, "packing"), 1)
        self.assertEqual([x["text"] for x in plan["lists"]["packing"]], ["充电器"])

    def test_remove_items_by_text_and_id(self):
        plan = base_plan()
        a = lists.add_item(plan, "todo", "订票")
        b = lists.add_item(plan, "todo", "出发前再看天气")
        hit, misses = lists.remove_items(plan, "todo", texts=["订票"], ids=[b["id"]])
        self.assertEqual(len(hit), 2)
        self.assertEqual(plan["lists"]["todo"], [])
        self.assertEqual(misses, [])

    def test_unknown_kind_rejected(self):
        plan = base_plan()
        with self.assertRaises(ValueError):
            lists.add_item(plan, "shopping", "东西")


class ToolEntryTests(unittest.TestCase):
    def _patches(self, plan):
        return (
            mock.patch.object(lists.db, "get_edit_scope", return_value={"trip_id": 3, "user_id": 9}),
            mock.patch.object(lists.db, "get_trip", return_value={"id": 3, "plan": plan}),
        )

    def test_generate_returns_wrapper_and_counts(self):
        plan = base_plan()
        p1, p2 = self._patches(plan)
        with p1, p2:
            with mock.patch.object(lists.db, "update_trip_plan", side_effect=AssertionError("工具不直接写库")):
                out = lists.edit("tok", "generate", kind="packing")
        self.assertEqual(out["section"], "lists")
        self.assertGreater(out["added"]["packing"], 5)
        self.assertEqual(out["added"]["todo"], 0)
        self.assertIn("已加入", out["message"])
        self.assertEqual(len(out["plan"]["lists"]["packing"]), out["added"]["packing"])

    def test_generate_second_time_adds_zero(self):
        plan = base_plan()
        p1, p2 = self._patches(plan)
        with p1, p2:
            first = lists.edit("tok", "generate", kind="packing")
        p1, p2 = self._patches(first["plan"])
        with p1, p2:
            second = lists.edit("tok", "generate", kind="packing")
        self.assertEqual(second["added"]["packing"], 0)
        self.assertIn("没有新增", second["message"])

    def test_check_uncheck_and_remove(self):
        plan = base_plan()
        lists.add_item(plan, "packing", "身份证")
        lists.add_item(plan, "packing", "充电器")
        p1, p2 = self._patches(plan)
        with p1, p2:
            ck = lists.edit("tok", "check", kind="packing", texts=["身份证"])
            self.assertIn("已勾选", ck["message"])
            self.assertTrue(ck["plan"]["lists"]["packing"][0]["done"])
            un = lists.edit("tok", "uncheck", kind="packing", text="身份证")
            self.assertFalse(un["plan"]["lists"]["packing"][0]["done"])
            rm = lists.edit("tok", "remove", kind="packing", texts=["充电器"])
            self.assertEqual([x["text"] for x in rm["plan"]["lists"]["packing"]], ["身份证"])
            with self.assertRaises(ToolError):
                lists.edit("tok", "remove", kind="packing", texts=["不存在"])

    def test_missing_token(self):
        with mock.patch.object(lists.db, "get_edit_scope", return_value=None):
            with self.assertRaises(ToolError):
                lists.edit("bad", "generate", kind="packing")


class BagAndTemplateTests(unittest.TestCase):
    def test_bags_normalize_and_limits(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [{"text": "身份证"}],
            "bags": [
                {"id": "b1", "name": "登机箱", "limit_g": 7000, "color": "#2e6e8e"},
                {"name": "登机箱", "limit_g": 5000},          # 重名丢弃
                {"name": "  ", "limit_g": 5000},              # 空名丢弃
                {"name": "背包", "limit_g": 300},             # 400g 以下 → 0（不限）
                {"name": "大箱", "limit_g": 999999},          # 超范围 → 0
                {"name": "手提", "limit_g": "abc", "color": "#bad"},
                {"name": "A"}, {"name": "B"}, {"name": "C"}, {"name": "D"}, {"name": "E"},
            ]}}
        out = lists.normalize(plan)
        bags = out["bags"]
        self.assertEqual(len(bags), 8, "箱包上限 8 个")
        self.assertEqual(bags[0]["name"], "登机箱")
        self.assertEqual(bags[0]["limit_g"], 7000)
        self.assertEqual(bags[0]["color"], "#2e6e8e")
        self.assertEqual(bags[1]["limit_g"], 0, "非法限重归 0（不限）")
        self.assertEqual(bags[1]["color"], lists.BAG_COLORS[0], "非法颜色回退预设色")
        self.assertEqual(len({b["id"] for b in bags}), len(bags), "箱包 id 唯一")
        self.assertTrue(all(b["id"].startswith("b") for b in bags))
        item = out["packing"][0]
        self.assertEqual(item["bag_id"], "", "未指定箱包默认空")
        self.assertEqual(item["weight_g"], 0, "未填重量默认 0")

    def test_bag_id_and_weight_validation(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [
                {"text": "相机", "bag_id": "b1", "weight_g": 800},
                {"text": "幽灵箱", "bag_id": "nope", "weight_g": -5},
                {"text": "超重", "bag_id": "b1", "weight_g": 999999},
            ],
            "todo": [{"text": "订票", "bag_id": "b1", "weight_g": 800}],
            "bags": [{"id": "b1", "name": "背包", "limit_g": 7000}],
        }}
        out = lists.normalize(plan)
        pk = out["packing"]
        self.assertEqual(pk[0]["bag_id"], "b1")
        self.assertEqual(pk[0]["weight_g"], 800)
        self.assertEqual(pk[1]["bag_id"], "", "不存在的 bag_id 清空")
        self.assertEqual(pk[1]["weight_g"], 0, "负重量归 0")
        self.assertEqual(pk[2]["weight_g"], 50000, "超上限截到 50000")
        self.assertNotIn("bag_id", out["todo"][0], "todo 条目忽略箱包字段")
        self.assertNotIn("weight_g", out["todo"][0])

    def test_delete_bag_unbinds_but_keeps_item(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [{"text": "相机", "bag_id": "b1", "weight_g": 800}],
            "bags": [],
        }}
        out = lists.normalize(plan)
        self.assertEqual(out["packing"][0]["text"], "相机", "删箱包不删条目")
        self.assertEqual(out["packing"][0]["bag_id"], "", "删箱包后条目回到未分箱")
        self.assertEqual(out["packing"][0]["weight_g"], 800, "重量保留")

    def test_weight_summary(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [
                {"text": "相机", "bag_id": "b1", "weight_g": 800, "qty": 2},   # 1600
                {"text": "衣服", "bag_id": "b1", "weight_g": 500, "qty": 1},   # 500
                {"text": "充电宝", "bag_id": "", "weight_g": 250, "qty": 1},   # 250 未分箱
                {"text": "纸巾", "weight_g": 50, "qty": 4, "done": True},       # 200 未分箱
            ],
            "bags": [{"id": "b1", "name": "背包", "limit_g": 2000},
                     {"id": "b2", "name": "大箱", "limit_g": 0}],
        }}
        w = lists.weight_summary(plan)
        b1 = [b for b in w["bags"] if b["id"] == "b1"][0]
        b2 = [b for b in w["bags"] if b["id"] == "b2"][0]
        self.assertEqual(b1["used_g"], 2100, "按 weight_g × qty 汇总")
        self.assertTrue(b1["over"], "2100g 超过 2000g 限重")
        self.assertEqual(b1["over_g"], 100)
        self.assertFalse(b2["over"], "limit_g=0 不限重")
        self.assertEqual(w["unbagged_g"], 450, "未分箱 250 + 纸巾 200（含已备）")
        self.assertEqual(w["total_g"], 2550)

    def test_snapshot_items_excludes_state_fields(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [{"id": "p1", "text": "相机", "cat": "电子", "qty": 2, "done": True,
                         "auto": True, "assignee": "小王", "note": "备用电池", "bag_id": "b1",
                         "weight_g": 300}],
            "todo": [{"id": "t1", "text": "订票", "cat": "预订", "done": True, "auto": True}],
            "bags": [{"id": "b1", "name": "背包"}],
        }}
        snap_p = lists.snapshot_items(plan, "packing")
        self.assertEqual(snap_p, [{"text": "相机", "cat": "电子", "qty": 2, "note": "备用电池",
                                   "weight_g": 300}])
        for key in ("id", "done", "auto", "assignee", "bag_id"):
            self.assertNotIn(key, snap_p[0], "模板快照不保存 %s" % key)
        snap_t = lists.snapshot_items(plan, "todo")
        self.assertNotIn("weight_g", snap_t[0], "todo 模板不保存重量")

    def test_apply_template_dedupes_and_keeps_done(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [{"id": "p1", "text": "身份证", "cat": "证件", "done": True, "assignee": "我"}],
            "bags": [{"id": "b1", "name": "背包"}],
        }}
        tpl = [
            {"text": "身份证", "cat": "证件", "qty": 1, "note": "已有"},
            {"text": "相机", "cat": "电子", "qty": 2, "weight_g": 300, "note": ""},
            {"text": "相机", "cat": "电子", "qty": 1, "weight_g": 0, "note": "重复"},
        ]
        added, skipped = lists.apply_template_items(plan, "packing", tpl)
        self.assertEqual((added, skipped), (1, 2))
        items = plan["lists"]["packing"]
        self.assertEqual(len(items), 2)
        self.assertTrue(items[0]["done"], "已有条目的勾选态不被覆盖")
        self.assertEqual(items[0]["assignee"], "我")
        new = items[1]
        self.assertEqual(new["text"], "相机")
        self.assertEqual(new["weight_g"], 300, "模板里的克重被带过来")
        self.assertFalse(new["done"])
        self.assertFalse(new["auto"])
        self.assertEqual(new["assignee"], "")
        self.assertEqual(new["bag_id"], "")

    def test_tool_save_and_apply_template(self):
        plan = {"days": [{"index": 1}], "lists": {
            "packing": [{"id": "p1", "text": "身份证", "cat": "证件"}],
            "todo": [],
            "bags": [],
        }}
        saved_box = {}

        def fake_save(uid, name, kind, items):
            saved_box.update({"uid": uid, "name": name, "kind": kind, "items": items})
            return {"id": 9, "name": name, "kind": kind, "items": items, "updated": False}

        p1, p2 = ToolEntryTests._patches(None, plan)
        with p1, p2, mock.patch.object(lists.db, "save_template", side_effect=fake_save):
            out = lists.edit("tok", "save_template", kind="packing", name="周末短途")
        self.assertIn("已存为模板", out["message"])
        self.assertEqual(saved_box["name"], "周末短途")
        self.assertEqual(saved_box["uid"], 9)
        self.assertEqual(saved_box["items"][0]["text"], "身份证")

        tpl = {"id": 9, "name": "周末短途", "kind": "packing",
               "items": [{"text": "身份证", "cat": "证件", "qty": 1, "weight_g": 0, "note": ""},
                         {"text": "充电器", "cat": "电子", "qty": 1, "weight_g": 0, "note": ""}]}
        p1, p2 = ToolEntryTests._patches(None, plan)
        with p1, p2, mock.patch.object(lists.db, "get_template", return_value=tpl):
            out2 = lists.edit("tok", "apply_template", template_id=9)
        self.assertEqual(out2["added"], 1)
        self.assertEqual(out2["skipped"], 1)
        self.assertIn("已套用模板", out2["message"])
        self.assertEqual([x["text"] for x in out2["plan"]["lists"]["packing"]], ["身份证", "充电器"])

    def test_tool_template_not_found_lists_available(self):
        plan = {"days": [{"index": 1}], "lists": {"packing": [], "todo": [], "bags": []}}
        p1, p2 = ToolEntryTests._patches(None, plan)
        with p1, p2, mock.patch.object(lists.db, "list_templates", return_value=[{"name": "周末短途"}]), \
                mock.patch.object(lists.db, "get_template", return_value=None):
            with self.assertRaises(ToolError) as ctx:
                lists.edit("tok", "apply_template", kind="packing", name="不存在的")
            with self.assertRaises(ToolError):
                lists.edit("tok", "save_template", kind="packing", name="")
        self.assertIn("周末短途", str(ctx.exception), "找不到模板时应列出可用模板名")


if __name__ == "__main__":
    unittest.main()
