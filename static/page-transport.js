/* 智行 · 交通页：城际 booking 卡片网格 + 市内三层继承（整趟 / 当天 / 单段）+ 酒店往返段。
 * 布局参考 TREK Transports：页头条 + 响应式卡片网格 + 按天分段。
 * 通过 window.ZX 读写工作台状态，不直接碰 planner.js 的私有变量。
 */
(function () {
  "use strict";

  var P = { busy: false, armedDel: null,
    enrich: { timer: null, loading: false, seen: "", done: "", bad: {} } };

  function S() { return window.ZX.S; }
  function esc(s) { return window.ZX.esc(s); }
  function money(n) { return window.ZX.money(n); }
  function list(n) { return Array.prototype.slice.call(n || []); }

  var KIND_LABEL = { "in": "去程", "out": "返程", "x": "城际" };
  var STATUS_LABEL = { todo: "未订", confirmed: "已确认", cancelled: "已取消" };
  var MODES = ["步行", "公交", "地铁", "打车", "自驾"];

  function plan() { return S().plan || {}; }
  function hasPlan() { return !!(plan().days && plan().days.length); }

  function dayOf(idx) {
    return list(plan().days).filter(function (d) { return +d.index === +idx; })[0] || null;
  }
  function dayLabel(idx) {
    var d = dayOf(idx);
    if (!d) { return "D" + idx; }
    var date = String(d.date || "").slice(5);
    return "D" + d.index + (date ? " " + date : "") + (d.weekday ? " " + d.weekday : "");
  }

  function costsItems() {
    return (plan().costs && plan().costs.items) || [];
  }
  function costOfBooking(bid) {
    return costsItems().filter(function (it) { return it.booking_id === bid; })[0] || null;
  }

  function bookingsSorted() {
    return ZX.bookingsOf().slice().sort(function (a, b) {
      var da = +(a.day || 0), db = +(b.day || 0);
      if (da !== db) { return da - db; }
      var ta = String(a.depart || ""), tb = String(b.depart || "");
      if (ta === tb) { return 0; }
      if (!ta) { return 1; }
      if (!tb) { return -1; }
      return ta < tb ? -1 : 1;
    });
  }

  function intercitySummary() {
    var list = ZX.bookingsOf();
    var counts = { todo: 0, confirmed: 0, cancelled: 0 };
    var price = 0;
    list.forEach(function (b) {
      var st = b.status || "todo";
      counts[st] = (counts[st] || 0) + 1;
      if (st !== "cancelled") { price += Number(b.price) || 0; }
    });
    return { total: list.length, counts: counts, price: price };
  }

  /* ---------------- 图标与色调 ---------------- */
  function modeIcon(mode) {
    var m = String(mode || "");
    if (/飞机|航班/.test(m)) {
      return '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 3L3 10.6l6 2.3 2.3 6L21 3z"></path></svg>';
    }
    if (/高铁|动车|火车|地铁/.test(m)) {
      return '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="4" width="14" height="12" rx="3"></rect><path d="M5 10h14M8 20l2-3M16 20l-2-3"></path><circle cx="9" cy="13" r=".8" fill="currentColor"></circle><circle cx="15" cy="13" r=".8" fill="currentColor"></circle></svg>';
    }
    if (/汽车|大巴|公交|自驾/.test(m)) {
      return '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="5" width="16" height="11" rx="3"></rect><path d="M4 11h16M7 19v-3M17 19v-3"></path></svg>';
    }
    if (/轮渡|船/.test(m)) {
      return '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15l2-6h12l2 6M12 9V4M7 19c1.7 1.2 3.3 1.2 5 0 1.7 1.2 3.3 1.2 5 0"></path></svg>';
    }
    return '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5" cy="18.5" r="2"></circle><circle cx="19" cy="5.5" r="2"></circle><path d="M7 18.5h5a3.5 3.5 0 0 0 3.5-3.5V9A3.5 3.5 0 0 1 17 5.5"></path></svg>';
  }
  function modeTone(mode, kind) {
    var m = String(mode || "");
    if (/飞机|航班/.test(m)) { return "m-flight"; }
    if (/高铁|动车|火车/.test(m)) { return "m-train"; }
    if (/汽车|大巴/.test(m)) { return "m-bus"; }
    if (/轮渡|船/.test(m)) { return "m-ship"; }
    if (kind === "in" || kind === "out") { return "m-train"; }
    return "m-other";
  }

  /* ---------------- 城际卡片（TREK 式：路线 + 字段网格 + 底部票价/操作） ---------------- */
  function segmentHtml(b) {
    var segs = b.segments || [];
    if (!segs.length) { return ""; }
    return '<div class="tp-segs">' + segs.map(function (sg) {
      return '<span class="tp-seg">' + esc(sg.from || "?") + " " +
        esc(sg.depart || "—") + " → " + esc(sg.to || "?") + " " +
        esc(sg.arrive || "—") + (sg.code ? " · " + esc(sg.code) : "") + "</span>";
    }).join("") + "</div>";
  }

  function costTitleOf(b) {
    var kind = KIND_LABEL[b.kind] || "城际";
    var from = b.from || "", to = b.to || "";
    var route = from && to ? " " + from + "→" + to : "";
    var code = b.code ? " " + b.code : "";
    var text = (kind + " " + (b.mode || "") + code + route).replace(/\s+/g, " ").trim();
    return (text || "城际交通").slice(0, 40);
  }

  function dateLine(b) {
    var d = dayOf(b.day);
    var date = b.depart_date || (d && d.date) || "";
    var bits = [];
    if (b.day) { bits.push("D" + b.day); }
    if (date) { bits.push(String(date).slice(5)); }
    if (d && d.weekday) { bits.push(d.weekday); }
    return bits.join(" · ") || "—";
  }

  function fieldHtml(label, val) {
    if (!val) { return ""; }
    return '<div class="tp-f"><span>' + label + "</span><b>" + esc(val) + "</b></div>";
  }

  function bookingCardHtml(b) {
    var id = b.id;
    var st = b.status || "todo";
    var from = b.from || "";
    var to = b.to || "";
    var dep = b.depart || "";
    var arr = b.arrive || "";
    var travelers = (b.travelers || []).join("、");
    var tone = modeTone(b.mode, b.kind);
    var kindLabel = KIND_LABEL[b.kind] || "城际";
    var modeLabel = b.mode || "交通";

    var cost = costOfBooking(id);
    var costHtml = "";
    if (cost) {
      costHtml = '<div class="tp-costrow"><button class="tp-cost-link" data-act="goto-cost" data-id="' + esc(id) +
        '">已记支出 ' + money(cost.amount) + " → 费用页</button>";
      if (Number(cost.amount) !== Number(b.price)) {
        costHtml += '<span class="tp-cost-diff">票价 ' + money(b.price) + "</span>";
      }
      costHtml += "</div>";
    } else if (Number(b.price) > 0) {
      costHtml = '<div class="tp-costrow"><button class="pbtn sm" data-act="record-cost" data-id="' + esc(id) +
        '">记为支出 ' + money(b.price) + "</button></div>";
    }

    return '<article class="tp-card ' + tone + " s-" + esc(st) + '" data-bk-card="' + esc(id) +
      '" data-focus-key="bk:' + esc(id) + '" tabindex="0" role="group" aria-label="' +
      esc(kindLabel + " " + (from || "—") + " 到 " + (to || "—")) + '">' +
      '<div class="tp-top">' +
        '<span class="tp-ic" aria-hidden="true">' + modeIcon(b.mode) + "</span>" +
        '<span class="tp-kind">' + esc(kindLabel) + "</span>" +
        '<span class="tp-mode">' + esc(modeLabel) + "</span>" +
        (b.code ? '<span class="tp-code">' + esc(b.code) + "</span>" : "") +
        '<span class="tp-status ' + esc(st) + '">' + esc(STATUS_LABEL[st] || "未订") + "</span>" +
      "</div>" +
      '<div class="tp-route">' +
        '<div class="tp-end from"><b>' + esc(from || "出发地") + "</b>" +
          '<small' + (dep ? "" : ' class="empty"') + ">" + esc(dep || "时刻未填") + "</small></div>" +
        '<span class="tp-arrow" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h15M13 6l6 6-6 6"></path></svg></span>' +
        '<div class="tp-end to"><b>' + esc(to || "目的地") + "</b>" +
          '<small' + (arr ? "" : ' class="empty"') + ">" + esc(arr || (dep ? "到达未填" : "—")) + "</small></div>" +
      "</div>" +
      '<div class="tp-fields">' +
        fieldHtml("日期 / 天", dateLine(b)) +
        fieldHtml("座位", b.seat) +
        fieldHtml("确认号", b.confirm) +
        fieldHtml("旅客", travelers || ((b.travelers || []).length ? b.travelers.length + " 人" : "")) +
      "</div>" +
      segmentHtml(b) +
      costHtml +
      '<div class="tp-foot">' +
        (Number(b.price) > 0 ? '<span class="tp-price">' + money(b.price) + "</span>" : "") +
        '<span class="tp-ops">' +
          '<button class="tp-op" data-act="edit-booking" data-id="' + esc(id) + '">编辑</button>' +
          '<button class="tp-op danger' + (P.armedDel === id ? " armed" : "") + '" data-act="del-booking" data-id="' + esc(id) + '">' +
            (P.armedDel === id ? "再点一次删除" : "删除") + "</button>" +
        "</span>" +
      "</div>" +
    "</article>";
  }

  function intercityHtml() {
    var bs = bookingsSorted();
    var hasIn = bs.some(function (b) { return b.kind === "in"; });
    var hasOut = bs.some(function (b) { return b.kind === "out"; });
    var body;
    if (!bs.length) {
      body = '<div class="pg-empty-blk">' +
        "<p>还没有城际交通。加上去程和返程，行程首尾时间会按车次对齐。</p>" +
        '<div class="pg-empty-acts">' +
          '<button class="pbtn primary sm" data-act="new-booking" data-kind="in">＋ 去程</button>' +
          '<button class="pbtn sm" data-act="new-booking" data-kind="out">＋ 返程</button>' +
        "</div></div>";
    } else {
      var nextKind = !hasIn ? "in" : (!hasOut ? "out" : "x");
      var nextLabel = nextKind === "in" ? "加去程" : nextKind === "out" ? "加返程" : "加城际段";
      var inRow = bs.length % 3;
      var wideCls = inRow === 1 ? " span-2" : (inRow === 0 ? " span-3" : "");
      body = bs.map(bookingCardHtml).join("") +
        '<button class="tp-add' + wideCls + '" data-act="new-booking" data-kind="' + nextKind + '">' +
          "<b>＋</b><span>" + nextLabel + "</span><small>" +
          (nextKind === "x" ? "多城 / 中途一段" : "填车次与起讫，按天并进时间轴") + "</small>" +
        "</button>";
    }
    return '<section class="tp-sec" data-section="intercity">' +
      '<div class="sec-head"><div class="sec-title"><h3>城际交通</h3><span>' + bs.length + " 段</span></div></div>" +
      '<div class="tp-grid">' + body + "</div></section>";
  }

  /* ---------------- 市内交通（三层继承） ---------------- */
  function modeButtons(kind, active, attrs) {
    var html = "";
    if (kind === "day") {
      html += '<button class="seg-btn' + (active === "" ? " on" : "") + '"' + attrs +
        ' data-mode="" aria-pressed="' + (active === "" ? "true" : "false") + '">跟随整趟</button>';
    }
    MODES.forEach(function (m) {
      html += '<button class="seg-btn' + (active === m ? " on" : "") + '"' + attrs +
        ' data-mode="' + m + '" aria-pressed="' + (active === m ? "true" : "false") + '">' + m + "</button>";
    });
    return html;
  }

  function selectHtml(kind, dayIdx, current, extraAttr) {
    var inherited = "<option value=\"\"" + (current ? "" : " selected") + ">跟随当天（" +
      esc(ZX.dayMode(dayOf(dayIdx))) + "）</option>";
    var opts = MODES.map(function (m) {
      return "<option value=\"" + m + "\"" + (current === m ? " selected" : "") + ">" + m + "</option>";
    }).join("");
    return '<select class="leg-sel" ' + extraAttr + ' aria-label="选择这段的出行方式"' +
      (P.busy ? " disabled" : "") + ">" + inherited + opts + "</select>";
  }

  var TRANSIT_CFG = {
    "步行": { speed: 4.8, overhead: 0, net: 1.25 },
    "公交": { speed: 15.0, overhead: 8, net: 1.35 },
    "地铁": { speed: 20.0, overhead: 12, net: 1.30 },
    "打车": { speed: 28.0, overhead: 5, net: 1.32 },
    "自驾": { speed: 25.0, overhead: 6, net: 1.30 }
  };

  function haversineKm(a, b) {
    var r = 6371, rad = Math.PI / 180;
    var dp = (b[1] - a[1]) * rad, dl = (b[0] - a[0]) * rad;
    var h = Math.sin(dp / 2) * Math.sin(dp / 2) +
      Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * r * Math.asin(Math.sqrt(h));
  }

  function estimateLeg(mode, km, locked) {
    if (!locked && km < 0.3) {
      return { min: Math.round(km * 60 / 4.8), mode: "步行" };
    }
    var cfg = TRANSIT_CFG[mode] || TRANSIT_CFG["公交"];
    return { min: Math.round(km * cfg.net / cfg.speed * 60 + cfg.overhead), mode: mode || "公交" };
  }

  /* 老行程还没按新规则重算过：先用直线距离在前端拼出一份带真实地名的路段 */
  function fallbackLegs(day) {
    var stops = [];
    ZX.dayRows(day).forEach(function (r) {
      var it = r.it;
      if (it.lng == null || it.lat == null) { return; }
      if (r.k === "a" && !it.skipped) {
        stops.push({ kind: "a", item: it, seq: it.seq, name: it.name || "景点", lng: +it.lng, lat: +it.lat });
      } else if (r.k === "m") {
        stops.push({ kind: "m", item: it, seq: it.seq, name: it.name || "餐厅", lng: +it.lng, lat: +it.lat });
      }
    });
    var hotel = plan().hotel || {};
    var hasHotel = hotel.lng != null && hotel.lat != null && !!stops.length;
    if (!hasHotel && stops.length < 2) { return []; }
    var hnode = hasHotel
      ? { kind: "hotel", name: hotel.name || "住宿", lng: +hotel.lng, lat: +hotel.lat }
      : null;
    var dmode = ZX.dayMode(day);
    var hmode = (day.hotel_mode || "").trim();
    var legs = [];

    function add(src, dst, hotelDir) {
      var km = haversineKm([src.lng, src.lat], [dst.lng, dst.lat]);
      var own = hotelDir ? hmode : ((dst.item && (dst.item.transit_manual || "").trim()) || "");
      var seg = own || dmode;
      var got = estimateLeg(seg, km, !!own);
      legs.push({
        key: hotelDir ? "hotel:" + hotelDir : "seq:" + dst.seq,
        from: src.name, to: dst.name,
        from_kind: src.kind, to_kind: dst.kind,
        from_lng: src.lng, from_lat: src.lat,
        to_lng: dst.lng, to_lat: dst.lat,
        to_seq: hotelDir ? null : dst.seq,
        hotel: hotelDir || "",
        mode: got.mode, manual: !!own,
        km: Math.round(km * 100) / 100, min: got.min,
        source: "estimate", estimated: true
      });
    }

    if (hasHotel) { add(hnode, stops[0], "in"); }
    for (var i = 0; i < stops.length - 1; i++) { add(stops[i], stops[i + 1], ""); }
    if (hasHotel) { add(stops[stops.length - 1], hnode, "out"); }
    return legs;
  }

  function resolvePoint(day, leg, side) {
    var lng = leg[side + "_lng"], lat = leg[side + "_lat"];
    if (lng != null && lat != null) { return [+lng, +lat]; }
    var kind = leg[side + "_kind"], name = leg[side];
    if (kind === "hotel") {
      var h = plan().hotel || {};
      if (h.lng != null && h.lat != null) { return [+h.lng, +h.lat]; }
      return null;
    }
    var arr = (day.attractions || []).concat(day.meals || []);
    for (var i = 0; i < arr.length; i++) {
      if (arr[i].name === name && arr[i].lng != null && arr[i].lat != null) {
        return [+arr[i].lng, +arr[i].lat];
      }
    }
    return null;
  }

  function fmtCost(leg) {
    if (leg.cost == null) { return "—"; }
    if (Number(leg.cost) <= 0) { return "免费"; }
    return money(leg.cost);
  }

  function detailTitle(leg) {
    var head = leg.from + " → " + leg.to;
    if (!leg.segments || !leg.segments.length) { return head; }
    var parts = leg.segments.map(function (sg) {
      if (sg.type === "walk") {
        return "步行 " + (sg.distance_m || 0) + " 米" +
          (sg.duration_min ? "（" + sg.duration_min + " 分）" : "");
      }
      var seg = (sg.line || sg.name || "乘车") +
        (sg.from || sg.to ? " " + (sg.from || "?") + " → " + (sg.to || "?") : "") +
        (sg.stops ? "（经 " + sg.stops + " 站）" : "");
      if (sg.entrance) { seg += " · " + sg.entrance + " 进站"; }
      if (sg.exit) { seg += " · " + sg.exit + " 出站"; }
      if (sg.direction) { seg += " · " + sg.direction; }
      return seg;
    });
    return [head].concat(parts).join("\n");
  }

  function planCellHtml(leg) {
    var main = leg.summary || "—";
    var walk = "";
    if (leg.walk_m >= 100) {
      walk = '<small class="lt-walk">步行约 ' +
        (leg.walk_m >= 1000 ? (Math.round(leg.walk_m / 100) / 10) + " km" : leg.walk_m + " 米") + "</small>";
    }
    return '<span class="lt-plan-main">' + esc(main) + "</span>" + walk;
  }

  function sourceHtml(leg) {
    if (leg.provider_label) {
      return '<span class="lt-amap">' + esc(leg.provider_label) + "</span>";
    }
    return leg.estimated ? '<i class="est">估</i>' : "路线";
  }

  function legRowsHtml(day, legs) {
    return legs.map(function (leg) {
      var cur, selectAttr;
      if (leg.hotel) {
        cur = (day.hotel_mode || "").trim();
        selectAttr = 'data-sel="hotel" data-day="' + day.index + '"';
      } else {
        var row = leg.to_seq == null ? null : ZX.rowAt(day.index, leg.to_seq);
        cur = row ? (row.it.transit_manual || "").trim() : "";
        selectAttr = 'data-sel="leg" data-day="' + day.index + '" data-seq="' + leg.to_seq + '"';
      }
      var rowAttrs = leg.hotel
        ? ' data-thotel="' + day.index + '"' +
          (leg.hotel === "in" ? ' data-focus-key="hotel:' + day.index + '"' : "")
        : ' data-tleg="' + day.index + ":" + leg.to_seq +
          '" data-seq="' + leg.to_seq + '" data-focus-key="leg:' + day.index + ":" + leg.to_seq + '"';
      return "<tr" + rowAttrs + ">" +
        '<td class="lt-name" title="' + esc(leg.from + " → " + leg.to) + '">' +
          '<span class="lt-route">' + esc(leg.from) + '<i class="lt-arr" aria-hidden="true">→</i>' +
          esc(leg.to) + "</span></td>" +
        "<td>" + selectHtml("leg", day.index, cur, selectAttr) + "</td>" +
        '<td class="lt-plan" title="' + esc(detailTitle(leg)) + '">' + planCellHtml(leg) + "</td>" +
        '<td class="lt-num">' + (leg.min || 0) + " 分</td>" +
        '<td class="lt-num lt-cost" title="' + esc(leg.cost_label || "") + '">' + esc(fmtCost(leg)) + "</td>" +
        '<td class="lt-num">' + (leg.km || 0) + " km</td>" +
        '<td class="lt-src">' + sourceHtml(leg) + "</td></tr>";
    }).join("");
  }

  function dayBlockHtml(day) {
    var own = (day.transportation || "").trim();
    var dn = ((Number(day.index) - 1) % 4) + 1;
    var legs = Array.isArray(day.legs) ? day.legs : fallbackLegs(day);
    var body = legs.length
      ? '<table class="leg-table"><thead><tr><th>路段</th><th>方式</th><th class="lt-plan">线路 / 方案</th>' +
        '<th class="lt-num">用时</th><th class="lt-num">花费</th><th class="lt-num lt-km">里程</th>' +
        '<th class="lt-src">来源</th></tr></thead>' +
        "<tbody>" + legRowsHtml(day, legs) + "</tbody></table>"
      : '<div class="tday-empty">这天没有可规划的带位置地点（景点或餐厅缺少坐标）</div>';
    var opts = '<option value=""' + (!own ? " selected" : "") + ">跟随整趟（" + esc(ZX.tripMode()) + "）</option>" +
      MODES.map(function (m) {
        return '<option value="' + m + '"' + (own === m ? " selected" : "") + ">" + m + "</option>";
      }).join("");

    return '<section class="tp-day" data-tday="' + day.index + '" data-focus-key="day:' + day.index + '">' +
      '<div class="tp-day-head">' +
        '<div class="tp-day-title">' +
          '<span class="dnum' + (dn > 1 ? " d" + dn : "") + '">D' + day.index + "</span>" +
          '<span class="tp-day-date">' + esc(String(day.date || "").slice(5)) +
            (day.weekday ? " " + esc(day.weekday) : "") + "</span>" +
        "</div>" +
        '<select class="leg-sel day-mode-sel" data-day-mode="' + day.index +
          '" aria-label="D' + day.index + ' 当天出行方式"' + (P.busy ? " disabled" : "") + ">" + opts + "</select>" +
      "</div>" +
      '<div class="tp-day-body">' + body + "</div>" +
    "</section>";
  }

  function localHtml() {
    var p = plan();
    var defaults = '<div class="tp-default" data-ttrip data-focus-key="trip">' +
      '<div class="tp-def-lab"><b>市内默认方式</b></div>' +
      '<div class="seg-btns">' +
        modeButtons("trip", ZX.tripMode(), ' data-act="set-trip-mode"' + (P.busy ? " disabled" : "")) +
      "</div></div>";
    var days = list(p.days).map(dayBlockHtml).join("");
    return '<section class="tp-local" data-section="local">' +
      '<div class="sec-head"><div class="sec-title"><h3>市内交通</h3></div></div>' +
      defaults +
      '<div class="tday-list">' + days + "</div>" +
    "</section>";
  }

  /* ---------------- 高德线路明细：打开交通页后按需补全 ---------------- */
  function enrichEntries() {
    var out = [];
    list(plan().days).forEach(function (day) {
      var legs = Array.isArray(day.legs) ? day.legs : fallbackLegs(day);
      legs.forEach(function (leg) {
        out.push({
          id: day.index + ":" + leg.key, day: day.index, leg: leg,
          from: resolvePoint(day, leg, "from"), to: resolvePoint(day, leg, "to")
        });
      });
    });
    return out;
  }

  function enrichSig(entries) {
    return entries.map(function (e) {
      var a = e.from || [0, 0], b = e.to || [0, 0];
      return e.id + ":" + (e.leg.mode || "") + ":" + (e.leg.from || "") + ">" +
        (e.leg.to || "") + ":" + a.join(",") + ";" + b.join(",");
    }).join("|");
  }

  function applyDetails(details, byId) {
    Object.keys(details || {}).forEach(function (id) {
      var leg = byId[id], d = details[id];
      if (!leg || !d) { return; }
      if ((leg.mode || "") !== (d.mode || "")) { return; }
      ["km", "min", "cost", "cost_label", "walk_m", "transfers", "lines", "summary",
        "segments", "provider", "provider_label", "estimated", "traffic_lights", "toll"
      ].forEach(function (k) {
        if (d[k] !== undefined) { leg[k] = d[k]; }
      });
      leg.detail = true;
    });
  }

  function scheduleEnrich() {
    var E = P.enrich;
    if (E.timer) { clearTimeout(E.timer); }
    E.timer = setTimeout(function () { E.timer = null; runEnrich(); }, 160);
  }

  function runEnrich() {
    var E = P.enrich;
    if (S().page !== "transport" || !S().tripId || !hasPlan() || E.loading) { return; }
    var entries = enrichEntries();
    if (!entries.length) { return; }
    var sig = enrichSig(entries);
    if (E.seen !== sig) { E.seen = sig; E.bad = {}; }
    var byId = {}, payload = [];
    entries.forEach(function (e) {
      byId[e.id] = e.leg;
      if (E.bad[e.id] || e.leg.detail || !e.from || !e.to) { return; }
      payload.push({
        id: e.id, mode: e.leg.mode || "",
        from_lng: e.from[0], from_lat: e.from[1], to_lng: e.to[0], to_lat: e.to[1]
      });
    });
    if (!payload.length) { return; }
    E.loading = true;
    var tripAt = S().tripId;
    ZX.api("/api/trips/" + tripAt + "/legs/enrich", { method: "POST", body: { legs: payload } })
      .then(function (r) {
        E.loading = false;
        if (S().tripId !== tripAt) { return; }
        applyDetails((r && r.details) || {}, byId);
        ((r && r.failed) || []).forEach(function (id) { E.bad[id] = true; });
        render();
      })
      .catch(function () {
        E.loading = false;
      });
  }

  function render() {
    var root = document.getElementById("tab-transport");
    if (!root) { return; }
    if (!hasPlan()) {
      root.innerHTML = '<div class="pg-empty"><p class="eyebrow">交通</p><h2>还没有行程</h2>' +
        "<p>先让智行排一份，再来这里配交通 / 记账 / 列清单。</p>" +
        '<button class="pbtn primary" data-act="go-plan">去排行程</button></div>';
      return;
    }
    var ic = intercitySummary();
    var sub = "城际 " + ic.total + " 段 · 票价 " + money(ic.price) +
      " · 市内默认 " + esc(ZX.tripMode());

    root.innerHTML = '<div class="zx-page zx-transport" data-page="transport">' +
      '<header class="pg-bar">' +
        '<div class="pg-lead"><div class="pg-title"><h2>交通</h2>' +
        '<p class="pg-sub">' + sub + "</p></div></div>" +
        '<div class="pg-acts">' +
          '<button class="pbtn primary" data-act="new-booking" data-kind="x">＋ 城际段</button>' +
        "</div>" +
      "</header>" +
      intercityHtml() + localHtml() +
      "</div>";

    consumeFocus(root);
    scheduleEnrich();
  }

  function consumeFocus(root) {
    var f = S().transportFocus;
    if (!f) { return; }
    S().transportFocus = null;
    var key = "";
    if (f.type === "trip") { key = "trip"; }
    else if (f.type === "day") { key = "day:" + f.day; }
    else if (f.type === "leg") { key = "leg:" + f.day + ":" + f.seq; }
    else if (f.type === "hotel") { key = "hotel:" + f.day; }
    else if (f.type === "booking") { key = "bk:" + f.id; }
    if (!key) { return; }
    var nodes = root.querySelectorAll("[data-focus-key]");
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].getAttribute("data-focus-key") === key) {
        flash(nodes[i]);
        break;
      }
    }
  }

  function flash(node) {
    if (!node) { return; }
    try { node.scrollIntoView({ block: "center", behavior: "smooth" }); } catch (e) { node.scrollIntoView(); }
    node.classList.add("zx-flash");
    setTimeout(function () { node.classList.remove("zx-flash"); }, 2100);
  }

  function busyCall(fn) {
    P.busy = true;
    render();
    Promise.resolve().then(fn).then(function () {
      P.busy = false;
      render();
    }, function () {
      P.busy = false;
      render();
    });
  }

  function onAct(act, btn) {
    var id = btn.dataset.id;
    if (act === "go-plan") { ZX.gotoTab("plan", true); return; }
    if (act === "new-booking") { ZX.newBooking(btn.dataset.kind || "x"); return; }
    if (act === "edit-booking") { ZX.openBookingSheet(id); return; }
    if (act === "del-booking") {
      if (P.armedDel === id) {
        P.armedDel = null;
        busyCall(function () { return ZX.deleteBooking(id); });
      } else {
        P.armedDel = id;
        render();
        setTimeout(function () {
          if (P.armedDel === id) { P.armedDel = null; if (S().page === "transport") { render(); } }
        }, 3000);
      }
      return;
    }
    if (act === "record-cost") {
      var b = ZX.bookingOf(id);
      if (!b) { return; }
      if (costOfBooking(id)) { ZX.S.costsFocus = { type: "booking", booking_id: id }; ZX.gotoTab("costs"); return; }
      ZX.editSection("costs", function (plan) {
        plan.costs = plan.costs || { items: [] };
        plan.costs.items = plan.costs.items || [];
        plan.costs.items.push({
          id: "c" + Date.now(), day: b.day || null, category: "交通",
          title: costTitleOf(b), amount: Number(b.price) || 0, note: "",
          booking_id: b.id, at: ZX.hmNow()
        });
      }, { immediate: true });
      ZX.toast("已记为支出 " + money(b.price));
      return;
    }
    if (act === "goto-cost") {
      ZX.S.costsFocus = { type: "booking", booking_id: id };
      ZX.gotoTab("costs");
      return;
    }
    if (act === "set-trip-mode") {
      var m = btn.dataset.mode || "";
      if (!m || m === ZX.tripMode()) { return; }
      busyCall(function () { return ZX.setTransport(m); });
      return;
    }
  }

  P.bind = function () {
    var root = document.getElementById("tab-transport");
    if (!root || root._zxBound) { return; }
    root._zxBound = true;
    root.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-act]");
      if (btn) { onAct(btn.dataset.act, btn); return; }
      var card = e.target.closest("[data-bk-card]");
      if (card && !e.target.closest("button,select,a,input")) {
        ZX.openBookingSheet(card.dataset.bkCard);
      }
    });
    root.addEventListener("change", function (e) {
      var daySel = e.target.closest("select[data-day-mode]");
      if (daySel) {
        var dd = +daySel.dataset.dayMode, dv = daySel.value;
        busyCall(function () { return ZX.setDayMode(dd, dv); });
        return;
      }
      var sel = e.target.closest("select[data-sel]");
      if (!sel) { return; }
      var day = +sel.dataset.day;
      if (sel.dataset.sel === "hotel") {
        var hv = sel.value;
        busyCall(function () { return ZX.setHotelLegMode(day, hv); });
      } else if (sel.dataset.sel === "leg") {
        var seq = +sel.dataset.seq, lv = sel.value;
        busyCall(function () { return ZX.setLegMode(day, seq, lv); });
      }
    });
    root.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" && e.key !== " ") { return; }
      var card = e.target.closest("[data-bk-card]");
      if (card && e.target === card) {
        e.preventDefault();
        ZX.openBookingSheet(card.dataset.bkCard);
      }
    });
  };

  P.render = render;

  window.ZXPages = window.ZXPages || {};
  window.ZXPages.transport = P;
})();
