# -*- coding: utf-8 -*-
"""高德市内路段明细：公交/地铁路线、步行、驾车与打车费。

只做「按坐标补全路段方案」这一件事：重算不调用它，交通页打开时按需批量补全；
结果按坐标+方式持久缓存，带限速和失败降级，失败时页面继续显示原有估算。
"""
import json
import os
import re
import threading
import time

import config
from ..net import NetError, get_json

_CACHE_FILE = os.path.join(config.DATA_DIR, "amap_legs_cache.json")
_TTL = int(os.environ.get("AMAP_LEG_TTL", "604800"))
_MIN_INTERVAL = 0.2
MAX_BATCH = 6
MODES = ("步行", "公交", "地铁", "打车", "自驾")

_LOCK = threading.RLock()
_CACHE = None
_LAST = [0.0]


def reset_cache():
    global _CACHE
    with _LOCK:
        _CACHE = None


def _load():
    global _CACHE
    with _LOCK:
        if _CACHE is None:
            try:
                with open(_CACHE_FILE, encoding="utf-8") as fh:
                    data = json.load(fh)
                _CACHE = data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                _CACHE = {}
        return _CACHE


def _save():
    try:
        os.makedirs(os.path.dirname(_CACHE_FILE), exist_ok=True)
        tmp = _CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_CACHE, fh, ensure_ascii=False)
        os.replace(tmp, _CACHE_FILE)
    except OSError:
        pass


def _cache_key(origin, dest, tag):
    return "%s|%.5f,%.5f|%.5f,%.5f" % (tag, origin[0], origin[1], dest[0], dest[1])


def _cache_get(key):
    with _LOCK:
        row = _load().get(key)
        if not isinstance(row, dict) or not isinstance(row.get("data"), dict):
            return None
        if time.time() - float(row.get("at") or 0) > _TTL:
            return None
        return row["data"]


def _cache_set(key, data):
    with _LOCK:
        _load()[key] = {"at": time.time(), "data": data}
        _save()


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fetch(url, params):
    if not config.AMAP_KEY:
        return None
    with _LOCK:
        wait = _MIN_INTERVAL - (time.time() - _LAST[0])
        if wait > 0:
            time.sleep(wait)
        _LAST[0] = time.time()
    query = dict(params, key=config.AMAP_KEY, output="json")
    for attempt in range(2):
        try:
            data = get_json(url, query, timeout=min(float(config.HTTP_TIMEOUT), 8.0), retries=0)
        except NetError:
            if attempt == 0:
                time.sleep(0.25)
                continue
            return None
        if str(data.get("status")) == "1":
            return data
        # 个人 Key QPS 很低：撞到限流等一下再试一次
        if str(data.get("infocode")) == "10021" and attempt == 0:
            time.sleep(0.8)
            continue
        return None
    return None


def _split_line_name(name):
    m = re.match(r"^([^（(]+)[（(](.*)[)）]\s*$", name)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return name, ""


def _city_name(city):
    return re.split(r"[\s,，、/·|\-]+", str(city or "").strip())[0]


def _bus_lines(transit):
    out = []
    for seg in transit.get("segments") or []:
        for line in ((seg.get("bus") or {}).get("buslines") or []):
            out.append(line)
    return out


def _has_subway(transit):
    for line in _bus_lines(transit):
        text = "%s %s" % (line.get("type") or "", line.get("name") or "")
        if "地铁" in text or "轻轨" in text or "磁浮" in text:
            return True
    return False


def _pick_transit(transits, mode):
    if not transits:
        return None
    if mode == "地铁":
        return next((t for t in transits if _has_subway(t)), transits[0])
    if mode == "公交":
        return next((t for t in transits if not _has_subway(t)), transits[0])
    return transits[0]


def _transit_detail(origin, dest, city, mode):
    city = _city_name(city)
    if not city:
        return None
    data = _fetch(config.AMAP_TRANSIT_URL, {
        "origin": "%.6f,%.6f" % origin,
        "destination": "%.6f,%.6f" % dest,
        "city": city, "cityd": city, "strategy": "0",
    })
    if not data:
        return None
    transits = (data.get("route") or {}).get("transits") or []
    chosen = _pick_transit(transits, mode)
    if not chosen:
        return None

    segments = []
    lines_short = []
    for seg in chosen.get("segments") or []:
        walking = seg.get("walking") or {}
        wdist = _num(walking.get("distance")) or 0
        wdur = _num(walking.get("duration")) or 0
        if wdist > 0 or wdur > 0:
            segments.append({
                "type": "walk",
                "distance_m": int(round(wdist)),
                "duration_min": max(1, int(round(wdur / 60.0))) if wdur > 0 else 0,
            })
        bus = seg.get("bus") or {}
        buslines = bus.get("buslines") or []
        if not buslines:
            continue
        line = buslines[0]
        name = str(line.get("name") or "").strip()
        typ = str(line.get("type") or "").strip()
        short, direction = _split_line_name(name)
        if "地铁" in typ or "地铁" in name or "轻轨" in typ:
            ltype = "subway"
        elif "火车" in typ or "铁路" in typ or "高铁" in typ:
            ltype = "rail"
        else:
            ltype = "bus"
        dep = line.get("departure_stop") or {}
        arr = line.get("arrival_stop") or {}
        via_stops = line.get("via_stops") or []
        stops = int(_num(line.get("via_num")) or len(via_stops) or 0)
        item = {
            "type": ltype,
            "line": short or name or "公交",
            "name": name,
            "direction": direction,
            "type_label": typ or ("地铁" if ltype == "subway" else "公交"),
            "from": str(dep.get("name") or "").strip(),
            "to": str(arr.get("name") or "").strip(),
            "stops": stops,
            "distance_m": int(round(_num(line.get("distance")) or 0)),
            "duration_min": max(1, int(round((_num(line.get("duration")) or 0) / 60.0)))
            if line.get("duration") else 0,
        }
        entrance = str((seg.get("entrance") or {}).get("name") or "").strip()
        exit_name = str((seg.get("exit") or {}).get("name") or "").strip()
        if entrance:
            item["entrance"] = entrance
        if exit_name:
            item["exit"] = exit_name
        segments.append(item)
        lines_short.append(item["line"])

    if not segments:
        return None
    dur = _num(chosen.get("duration")) or 0
    dist = _num(chosen.get("distance")) or 0
    cost = _num(chosen.get("cost"))
    walk_m = int(round(_num(chosen.get("walking_distance")) or 0))
    transfers = max(0, len(lines_short) - 1)
    summary = " → ".join(lines_short)
    if transfers:
        summary += "（换乘 %d 次）" % transfers
    return {
        "provider": "amap",
        "provider_label": "高德地铁" if mode == "地铁" else "高德公交",
        "mode": mode,
        "km": round(dist / 1000.0, 2),
        "min": max(1, int(round(dur / 60.0))) if dur > 0 else 0,
        "cost": round(cost, 2) if cost is not None else None,
        "cost_label": "票价",
        "walk_m": walk_m,
        "transfers": transfers,
        "lines": lines_short,
        "summary": summary,
        "segments": segments,
        "estimated": False,
    }


def _walking_detail(origin, dest):
    data = _fetch(config.AMAP_WALKING_URL, {
        "origin": "%.6f,%.6f" % origin,
        "destination": "%.6f,%.6f" % dest,
    })
    if not data:
        return None
    paths = (data.get("route") or {}).get("paths") or []
    if not paths:
        return None
    path = paths[0]
    dist = _num(path.get("distance")) or 0
    dur = _num(path.get("duration")) or 0
    if dist <= 0:
        return None
    mins = max(1, int(round(dur / 60.0))) if dur > 0 else 0
    return {
        "provider": "amap",
        "provider_label": "高德步行",
        "mode": "步行",
        "km": round(dist / 1000.0, 2),
        "min": mins,
        "cost": 0.0,
        "cost_label": "免费",
        "walk_m": int(round(dist)),
        "transfers": 0,
        "lines": [],
        "summary": "步行",
        "segments": [{"type": "walk", "distance_m": int(round(dist)), "duration_min": mins}],
        "estimated": False,
    }


def _driving_detail(origin, dest, mode):
    data = _fetch(config.AMAP_DRIVING_URL, {
        "origin": "%.6f,%.6f" % origin,
        "destination": "%.6f,%.6f" % dest,
        "strategy": "0",
    })
    if not data:
        return None
    route = data.get("route") or {}
    paths = route.get("paths") or []
    if not paths:
        return None
    path = paths[0]
    dist = _num(path.get("distance")) or 0
    dur = _num(path.get("duration")) or 0
    if dist <= 0:
        return None
    is_taxi = mode == "打车"
    if is_taxi:
        cost = _num(route.get("taxi_cost"))
        cost_label = "打车费"
    else:
        cost = _num(path.get("tolls"))
        cost_label = "过路费"
    mins = max(1, int(round(dur / 60.0))) if dur > 0 else 0
    out = {
        "provider": "amap",
        "provider_label": "高德打车" if is_taxi else "高德驾车",
        "mode": mode,
        "km": round(dist / 1000.0, 2),
        "min": mins,
        "cost": round(cost, 2) if cost is not None else None,
        "cost_label": cost_label,
        "walk_m": 0,
        "transfers": 0,
        "lines": [],
        "summary": "打车" if is_taxi else "驾车",
        "segments": [],
        "traffic_lights": int(_num(path.get("traffic_lights")) or 0),
        "estimated": False,
    }
    if not is_taxi:
        out["toll"] = round(_num(path.get("tolls")) or 0, 2)
    return out


def _detail_for(origin, dest, mode, city):
    if mode in ("公交", "地铁"):
        return _transit_detail(origin, dest, city, mode)
    if mode == "步行":
        return _walking_detail(origin, dest)
    if mode in ("打车", "自驾"):
        return _driving_detail(origin, dest, mode)
    return None


def enrich_batch(legs, city, limit=MAX_BATCH):
    """按客户端传来的路段列表补全高德明细；返回 {details, pending, failed}。

    details 以客户端给的 id（如 "1:seq:2"）为键；已缓存的不占 limit；
    超过 limit 的未缓存路段计入 pending，让前端下一批继续拿。
    """
    details, failed = {}, []
    pending = 0
    fetched = 0
    city = _city_name(city)
    for raw in legs if isinstance(legs, list) else []:
        if not isinstance(raw, dict):
            continue
        lid = str(raw.get("id") or "")[:80]
        if not lid:
            continue
        mode = str(raw.get("mode") or "").strip()
        if mode not in MODES:
            failed.append(lid)
            continue
        try:
            origin = (float(raw.get("from_lng")), float(raw.get("from_lat")))
            dest = (float(raw.get("to_lng")), float(raw.get("to_lat")))
        except (TypeError, ValueError):
            failed.append(lid)
            continue
        if not (-180 <= origin[0] <= 180 and -90 <= origin[1] <= 90
                and -180 <= dest[0] <= 180 and -90 <= dest[1] <= 90):
            failed.append(lid)
            continue
        tag = ("transit:" + mode) if mode in ("公交", "地铁") else (
            "walk" if mode == "步行" else ("drive:" + mode))
        key = _cache_key(origin, dest, tag)
        data = _cache_get(key)
        if data is None:
            if fetched >= limit:
                pending += 1
                continue
            fetched += 1
            if not config.AMAP_KEY or (mode in ("公交", "地铁") and not city):
                failed.append(lid)
                continue
            data = _detail_for(origin, dest, mode, city)
            if data is None:
                failed.append(lid)
                continue
            _cache_set(key, data)
        details[lid] = data
    return {"details": details, "pending": pending, "failed": failed}
