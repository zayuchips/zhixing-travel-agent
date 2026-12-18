# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/amap_legs.py（高德路段明细解析、缓存与批量预算）。"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.tools import amap_legs  # noqa: E402


def _transit_resp(bus_type="普通公交线路", bus_name="18路(富森美家居--麻柳湾站)"):
    return {
        "status": "1", "info": "OK",
        "route": {"transits": [{
            "cost": "4.0", "duration": "2820", "distance": "10246", "walking_distance": "1426",
            "segments": [
                {"walking": {"distance": "612", "duration": "565"},
                 "bus": {"buslines": [{
                     "name": bus_name, "type": bus_type,
                     "departure_stop": {"name": "太升路口站"},
                     "arrival_stop": {"name": "市二医院"},
                     "via_num": "5", "distance": "7158", "duration": "1967",
                     "via_stops": [{"name": "a"}, {"name": "b"}],
                 }]},
                 "entrance": {"name": "C口"}, "exit": {"name": "D口"}},
                {"walking": {"distance": "742", "duration": "699"}},
            ],
        }, {
            "cost": "3.0", "duration": "2500", "distance": "9000", "walking_distance": "300",
            "segments": [{"bus": {"buslines": [{
                "name": "地铁3号线(双流西站--成都医学院(新都校区))", "type": "地铁线路",
                "departure_stop": {"name": "市二医院"}, "arrival_stop": {"name": "春熙路"},
                "via_num": "6", "distance": "7860", "duration": "1020",
            }]}}],
        }]},
    }


class AmapLegsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [
            mock.patch.object(amap_legs, "_CACHE_FILE", os.path.join(self.tmp.name, "cache.json")),
            mock.patch.object(amap_legs.config, "AMAP_KEY", "test-key"),
            mock.patch.object(amap_legs, "_MIN_INTERVAL", 0),
        ]
        for p in self.patches:
            p.start()
        amap_legs.reset_cache()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        amap_legs.reset_cache()
        self.tmp.cleanup()

    def _leg(self, mode="公交", lid="1:seq:2"):
        return {"id": lid, "mode": mode, "from_lng": 104.0797, "from_lat": 30.6686,
                "to_lng": 104.0843, "to_lat": 30.6510}

    def test_transit_detail_has_lines_cost_time_walk(self):
        with mock.patch.object(amap_legs, "get_json", return_value=_transit_resp()) as gj:
            res = amap_legs.enrich_batch([self._leg("公交")], "成都")
        detail = res["details"]["1:seq:2"]
        self.assertEqual(detail["provider_label"], "高德公交")
        self.assertEqual(detail["lines"], ["18路"])
        self.assertEqual(detail["cost"], 4.0)
        self.assertEqual(detail["cost_label"], "票价")
        self.assertEqual(detail["min"], 47, "2820 秒 → 47 分钟")
        self.assertEqual(detail["km"], 10.25)
        self.assertEqual(detail["walk_m"], 1426)
        self.assertEqual(detail["segments"][1]["from"], "太升路口站")
        self.assertEqual(detail["segments"][1]["to"], "市二医院")
        self.assertEqual(detail["segments"][1]["stops"], 5)
        self.assertEqual(detail["segments"][1]["entrance"], "C口")
        self.assertEqual(detail["summary"], "18路")
        self.assertFalse(detail["estimated"])
        self.assertEqual(gj.call_args[0][0], amap_legs.config.AMAP_TRANSIT_URL)

    def test_subway_mode_prefers_subway_and_bus_prefers_bus(self):
        resp = _transit_resp()
        # 把地铁候选放前面，公交模式仍应挑不含地铁的那条
        resp["route"]["transits"].reverse()
        with mock.patch.object(amap_legs, "get_json", return_value=resp) as gj:
            amap_legs.reset_cache()
            bus = amap_legs.enrich_batch([self._leg("公交")], "成都")["details"]["1:seq:2"]
            self.assertEqual(bus["lines"], ["18路"])
            amap_legs.reset_cache()
            sub = amap_legs.enrich_batch([self._leg("地铁")], "成都")["details"]["1:seq:2"]
            self.assertEqual(sub["lines"], ["地铁3号线"])
            self.assertEqual(sub["provider_label"], "高德地铁")
            self.assertEqual(sub["transfers"], 0)
            self.assertEqual(gj.call_count, 2)

    def test_walking_detail(self):
        resp = {"status": "1", "route": {"paths": [{"distance": "2759", "duration": "2207"}]}}
        with mock.patch.object(amap_legs, "get_json", return_value=resp):
            d = amap_legs.enrich_batch([self._leg("步行")], "成都")["details"]["1:seq:2"]
        self.assertEqual(d["provider_label"], "高德步行")
        self.assertEqual(d["km"], 2.76)
        self.assertEqual(d["min"], 37)
        self.assertEqual(d["cost"], 0.0)
        self.assertEqual(d["summary"], "步行")

    def test_taxi_has_taxi_cost_and_drive_has_tolls(self):
        resp = {"status": "1", "route": {"taxi_cost": "24", "paths": [
            {"distance": "10426", "duration": "1347", "tolls": "15", "traffic_lights": "14"}]}}
        with mock.patch.object(amap_legs, "get_json", return_value=resp):
            taxi = amap_legs.enrich_batch([self._leg("打车")], "成都")["details"]["1:seq:2"]
            self.assertEqual(taxi["cost"], 24.0)
            self.assertEqual(taxi["cost_label"], "打车费")
            self.assertEqual(taxi["km"], 10.43)
            self.assertEqual(taxi["min"], 22)
            amap_legs.reset_cache()
            drive = amap_legs.enrich_batch([self._leg("自驾")], "成都")["details"]["1:seq:2"]
            self.assertEqual(drive["cost"], 15.0)
            self.assertEqual(drive["cost_label"], "过路费")
            self.assertEqual(drive["traffic_lights"], 14)

    def test_cache_avoids_second_request(self):
        with mock.patch.object(amap_legs, "get_json", return_value=_transit_resp()) as gj:
            amap_legs.enrich_batch([self._leg("公交")], "成都")
            res = amap_legs.enrich_batch([self._leg("公交")], "成都")
        self.assertEqual(gj.call_count, 1)
        self.assertIn("1:seq:2", res["details"])

    def test_batch_limit_pending_and_failed(self):
        with mock.patch.object(amap_legs, "get_json", return_value=_transit_resp()) as gj:
            legs = [self._leg("公交", "1:seq:%d" % i) for i in range(1, 4)]
            legs[1]["from_lng"] = 104.09
            legs[2]["from_lng"] = 104.10
            res = amap_legs.enrich_batch(legs, "成都", limit=2)
        self.assertEqual(len(res["details"]), 2)
        self.assertEqual(res["pending"], 1)
        self.assertEqual(res["failed"], [])
        bad = amap_legs.enrich_batch([{"id": "x", "mode": "公交", "from_lng": "a"}], "成都")
        self.assertEqual(bad["failed"], ["x"])
        unknown = amap_legs.enrich_batch([{"id": "y", "mode": "飞碟",
                                           "from_lng": 104.0, "from_lat": 30.0,
                                           "to_lng": 104.1, "to_lat": 30.1}], "成都")
        self.assertEqual(unknown["failed"], ["y"])

    def test_api_failure_marks_failed_not_raise(self):
        with mock.patch.object(amap_legs, "get_json", return_value={"status": "0", "info": "err"}):
            res = amap_legs.enrich_batch([self._leg("公交")], "成都")
        self.assertEqual(res["details"], {})
        self.assertEqual(res["failed"], ["1:seq:2"])


if __name__ == "__main__":
    unittest.main()
