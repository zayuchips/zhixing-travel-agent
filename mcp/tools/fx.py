# -*- coding: utf-8 -*-
"""实际花费多币种：取 Frankfurter 汇率（1 外币 = X CNY），内存缓存 12 小时。

只在用户记账需要时调用；取不到就抛 FxError 让调用方提示手填，绝不静默按 1。
"""
import time

import config
from .. import net

CURRENCIES = ("CNY", "USD", "EUR", "JPY", "HKD", "GBP", "THB", "SGD", "KRW", "MYR", "AUD")

_CACHE = {}


class FxError(ValueError):
    """可读中文错误：汇率没取到 / 币种不支持。"""


def reset_cache():
    _CACHE.clear()


def rate_to_cny(currency, timeout=None):
    """返回 {currency, rate, source, at}；rate 为 1 外币折合人民币。"""
    cur = str(currency or "").strip().upper()
    if not cur:
        cur = "CNY"
    if cur not in CURRENCIES:
        raise FxError("不支持的币种：%s（支持 %s）" % (currency, " / ".join(CURRENCIES)))
    if cur == "CNY":
        return {"currency": "CNY", "rate": 1.0, "source": "fixed", "at": ""}

    now = time.time()
    hit = _CACHE.get(cur)
    if hit and now - hit[0] < getattr(config, "FX_CACHE_TTL", 43200):
        return dict(hit[1])

    try:
        data = net.get_json(getattr(config, "FX_URL", "https://api.frankfurter.app/latest"),
                            {"from": cur, "to": "CNY"},
                            timeout=timeout or getattr(config, "FX_TIMEOUT", 4))
    except Exception as e:  # noqa: BLE001  网络/解析失败都转可读错误
        raise FxError("汇率没取到：%s。可以手动填写汇率" % e)

    rates = data.get("rates") if isinstance(data, dict) else None
    if not isinstance(rates, dict) or "CNY" not in rates:
        raise FxError("汇率没取到：返回格式不正确。可以手动填写汇率")
    try:
        rate = float(rates.get("CNY"))
    except (TypeError, ValueError):
        raise FxError("汇率没取到：返回格式不正确。可以手动填写汇率")
    if not (0 < rate <= 100000):
        raise FxError("汇率没取到：数值不在合理范围。可以手动填写汇率")
    rate = round(rate, 6)
    at = str(data.get("date") or time.strftime("%Y-%m-%d"))[:10]
    out = {"currency": cur, "rate": rate, "source": "frankfurter", "at": at}
    _CACHE[cur] = (now, dict(out))
    return out
