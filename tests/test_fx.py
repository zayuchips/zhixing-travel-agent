# -*- coding: utf-8 -*-
"""单元测试：mcp/tools/fx.py（汇率解析、缓存、白名单与错误转换）。

离线运行：mock mcp.net.get_json，不访问公网。
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp import net  # noqa: E402
from mcp.tools import fx  # noqa: E402


class FxTests(unittest.TestCase):
    def setUp(self):
        fx.reset_cache()

    def tearDown(self):
        fx.reset_cache()

    def test_parses_rate_and_source(self):
        payload = {"base": "USD", "date": "2026-12-16", "rates": {"CNY": 7.1234567}}
        with mock.patch.object(fx.net, "get_json", return_value=payload) as m:
            got = fx.rate_to_cny("USD")
        self.assertEqual(got["rate"], 7.123457, "汇率保留 6 位小数")
        self.assertEqual(got["source"], "frankfurter")
        self.assertEqual(got["at"], "2026-12-16")
        self.assertEqual(got["currency"], "USD")
        args, kwargs = m.call_args
        self.assertEqual(args[1], {"from": "USD", "to": "CNY"})
        self.assertTrue(args[0].startswith("https://"), "请求的是配置的汇率地址")

    def test_cache_hit_and_reset(self):
        payload = {"date": "2026-12-16", "rates": {"CNY": 7.12}}
        with mock.patch.object(fx.net, "get_json", return_value=payload) as m:
            fx.rate_to_cny("USD")
            fx.rate_to_cny("USD")
            self.assertEqual(m.call_count, 1, "缓存命中不应重复请求")
            fx.reset_cache()
            fx.rate_to_cny("USD")
            self.assertEqual(m.call_count, 2, "reset_cache 后应重新请求")

    def test_cny_returns_fixed_without_network(self):
        with mock.patch.object(fx.net, "get_json", side_effect=AssertionError("CNY 不应联网")) as m:
            got = fx.rate_to_cny("CNY")
        self.assertEqual(got["rate"], 1.0)
        self.assertEqual(got["source"], "fixed")
        self.assertEqual(got["at"], "")
        self.assertEqual(m.call_count, 0)

    def test_unsupported_currency(self):
        with mock.patch.object(fx.net, "get_json", side_effect=AssertionError("不应发请求")):
            with self.assertRaises(fx.FxError):
                fx.rate_to_cny("XYZ")
        with self.assertRaises(fx.FxError):
            fx.rate_to_cny("BTC")

    def test_bad_payload_raises_readable_error(self):
        for bad in ({"rates": {}}, {"rates": {"CNY": "abc"}}, {"rates": {"CNY": -1}},
                    {"rates": {"CNY": 0}}, {}, "oops"):
            fx.reset_cache()
            with mock.patch.object(fx.net, "get_json", return_value=bad):
                with self.assertRaises(fx.FxError) as ctx:
                    fx.rate_to_cny("HKD")
            msg = str(ctx.exception)
            self.assertIn("汇率没取到", msg)
            self.assertIn("手动填写", msg)

    def test_network_error_becomes_readable(self):
        with mock.patch.object(fx.net, "get_json", side_effect=net.NetError("timeout")):
            with self.assertRaises(fx.FxError) as ctx:
                fx.rate_to_cny("JPY")
        msg = str(ctx.exception)
        self.assertIn("汇率没取到", msg)
        self.assertIn("手动填写", msg)

    def test_lowercase_currency_normalized(self):
        payload = {"date": "2026-12-16", "rates": {"CNY": 0.92}}
        with mock.patch.object(fx.net, "get_json", return_value=payload) as m:
            got = fx.rate_to_cny("eur")
        self.assertEqual(got["currency"], "EUR")
        self.assertEqual(got["rate"], 0.92)
        self.assertEqual(m.call_args[0][1]["from"], "EUR")

    def test_whitelist_contains_eleven_currencies(self):
        self.assertEqual(len(fx.CURRENCIES), 11)
        for cur in ("CNY", "USD", "EUR", "JPY", "HKD", "GBP", "THB", "SGD", "KRW", "MYR", "AUD"):
            self.assertIn(cur, fx.CURRENCIES)


if __name__ == "__main__":
    unittest.main()
