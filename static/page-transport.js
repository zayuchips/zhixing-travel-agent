/* 智行 · 交通页：城际 booking 卡片网格 + 市内三层继承（整趟 / 当天 / 单段）+ 酒店往返段。
 * 布局参考 TREK Transports：页头条 + 响应式卡片网格 + 按天分段。
 * 通过 window.ZX 读写工作台状态，不直接碰 planner.js 的私有变量。
 */
(function () {
  "use strict";

  var P = { busy: false, armedDel: null };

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

  function fieldHtml(label, val, empty) {
    return '<div class="tp-f' + (empty ? " empty" : "") + '"><span>' + label + "</span><b>" +
      esc(val || "—") + "</b></div>";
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
        '">已记支出 ' + money(cost.amount) + "（来自预订）→ 去费用页看</button>";
      if (Number(cost.amount) !== Number(b.price)) {
        costHtml += '<span class="tp-cost-diff">票价 ' + money(b.price) + "</span>";
      }
      costHtml += "</div>";
    } else if (Number(b.price) > 0) {
      costHtml = '<div class="tp-costrow"><button class="pbtn sm" data-act="record-cost" data-id="' + esc(id) +
        '">记为实际支出 ' + money(b.price) + "</button></div>";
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
        fieldHtml("日期 / 天", dateLine(b), false) +
        fieldHtml("座位", b.seat, !b.seat) +
        fieldHtml("确认号", b.confirm, !b.confirm) +
        fieldHtml("旅客", travelers || ((b.travelers || []).length ? b.travelers.length + " 人" : ""), !travelers) +
      "</div>" +
      segmentHtml(b) +
      costHtml +
      '<div class="tp-foot">' +
        '<span class="tp-price' + (Number(b.price) > 0 ? "" : " empty") + '">' +
          (Number(b.price) > 0 ? money(b.price) : "票价未填") + "</span>" +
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
        "<p>还没有城际交通。加上去程和返程，行程的首尾时间会按车次自动收紧；" +
        "有 12306 / 机票确认短信也可以直接粘进下方对话框。</p>" +
        '<div class="pg-empty-acts">' +
          '<button class="pbtn primary sm" data-act="new-booking" data-kind="in">＋ 去程</button>' +
          '<button class="pbtn sm" data-act="new-booking" data-kind="out">＋ 返程</button>' +
        "</div></div>";
    } else {
      var nextKind = !hasIn ? "in" : (!hasOut ? "out" : "x");
      var nextLabel = nextKind === "in" ? "加去程" : nextKind === "out" ? "加返程" : "加城际段";
      body = bs.map(bookingCardHtml).join("") +
        '<button class="tp-add" data-act="new-booking" data-kind="' + nextKind + '">' +
          "<b>＋</b><span>" + nextLabel + "</span><small>" +
          (nextKind === "x" ? "多城 / 中途一段" : "填车次与起讫，并进按天时间轴") + "</small>" +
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

  function hotelRows(day, hl) {
    var hcur = (day.hotel_mode || "").trim();
    var name = hl.name || "住宿";
    function srcOf(leg) {
      var est = ["公交", "地铁"].indexOf(hl.mode) >= 0 || Number(leg.km || 0) < 0.35;
      return est ? '<i class="est">估</i>' : "路线";
    }
    var parts = [
      { label: "住处 → 首站", tip: "从「" + name + "」到当天第一站", leg: hl.to_first },
      { label: "末站 → 住处", tip: "从当天最后一站回「" + name + "」", leg: hl.from_last }
    ].filter(function (x) { return x.leg; });
    return parts.map(function (x, i) {
      return '<tr data-thotel="' + day.index + '"' + (i === 0 ? ' data-focus-key="hotel:' + day.index + '"' : "") + ">" +
        '<td class="lt-name" title="' + esc(x.tip) + '">' + esc(x.label) + "</td>" +
        "<td>" + selectHtml("hotel", day.index, hcur, 'data-sel="hotel" data-day="' + day.index + '"') + "</td>" +
        '<td class="lt-num">' + (x.leg.min || 0) + " 分</td>" +
        '<td class="lt-num">' + (x.leg.km || 0) + " km</td>" +
        '<td class="lt-src">' + srcOf(x.leg) + "</td></tr>";
    }).join("");
  }

  function spotLegRows(day) {
    var rows = ZX.dayRows(day);
    var prev = null, html = "";
    rows.forEach(function (r) {
      if (r.k !== "a") { return; }
      var it = r.it;
      if (prev && (it.transit_min || it.transit_km)) {
        var cur = (it.transit_manual || "").trim();
        html += '<tr data-tleg="' + day.index + ":" + r.it.seq + '" data-focus-key="leg:' +
          day.index + ":" + r.it.seq + '" data-seq="' + r.it.seq + '">' +
          '<td class="lt-name">' + esc(prev.name || "上一站") + " → " + esc(it.name || "") + "</td>" +
          "<td>" + selectHtml("leg", day.index, cur, 'data-sel="leg" data-day="' + day.index +
            '" data-seq="' + r.it.seq + '"') + "</td>" +
          '<td class="lt-num">' + (it.transit_min || 0) + " 分</td>" +
          '<td class="lt-num">' + (it.transit_km || 0) + " km</td>" +
          '<td class="lt-src">' + (it.transit_estimated ? '<i class="est">估</i>' : "路线") + "</td></tr>";
      }
      prev = it;
    });
    return html;
  }

  function dayBlockHtml(day) {
    var own = (day.transportation || "").trim();
    var mode = ZX.dayMode(day);
    var dn = ((Number(day.index) - 1) % 4) + 1;
    var hotel = day.hotel_leg ? hotelRows(day, day.hotel_leg) : "";
    var spots = spotLegRows(day);
    var body = hotel || spots
      ? '<table class="leg-table"><thead><tr><th>路段</th><th>方式</th><th class="lt-num">用时</th>' +
        '<th class="lt-num">里程</th><th class="lt-src">来源</th></tr></thead>' +
        "<tbody>" + hotel + spots + "</tbody></table>"
      : '<div class="tday-empty">这天没有需要通勤的路段（先加景点或住宿）</div>';

    return '<section class="tp-day" data-tday="' + day.index + '" data-focus-key="day:' + day.index + '">' +
      '<div class="tp-day-head">' +
        '<div class="tp-day-title">' +
          '<span class="dnum' + (dn > 1 ? " d" + dn : "") + '">D' + day.index + "</span>" +
          '<span class="tp-day-date">' + esc(String(day.date || "").slice(5)) +
            (day.weekday ? " " + esc(day.weekday) : "") + "</span>" +
          '<span class="tp-day-cur">当天 <b>' + esc(mode) + "</b> · " + (own ? "本天单独设" : "继承整趟") + "</span>" +
        "</div>" +
        '<div class="seg-btns">' +
          modeButtons("day", own, ' data-act="set-day-mode" data-day="' + day.index + '"' + (P.busy ? " disabled" : "")) +
        "</div>" +
      "</div>" +
      '<div class="tp-day-body">' + body + "</div>" +
    "</section>";
  }

  function localHtml() {
    var p = plan();
    var defaults = '<div class="tp-default" data-ttrip data-focus-key="trip">' +
      '<div class="tp-def-lab"><b>整趟默认</b><small>没单独指定的天与路段都跟这里</small></div>' +
      '<div class="seg-btns">' +
        modeButtons("trip", ZX.tripMode(), ' data-act="set-trip-mode"' + (P.busy ? " disabled" : "")) +
      "</div></div>";
    var days = list(p.days).map(dayBlockHtml).join("");
    return '<section class="tp-local" data-section="local">' +
      '<div class="sec-head"><div class="sec-title"><h3>市内交通</h3><span>每天怎么走 · 三段继承</span></div></div>' +
      defaults +
      '<div class="tday-list">' + days + "</div>" +
      '<p class="pg-foot">步行 / 自驾 / 打车走真实路网（OSRM）；公交 / 地铁为按速度估算并标「估」；' +
      "城际票价是你填写的记录，不代表已下单。</p>" +
    "</section>";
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
    var p = plan();
    var s = p.summary || {};
    var ic = intercitySummary();
    var sub = "城际 " + ic.total + " 段（已确认 " + ic.counts.confirmed + " · 未订 " +
      ic.counts.todo + " · 已取消 " + ic.counts.cancelled + "，票价合计 " + money(ic.price) +
      "，已取消不计）· 市内默认 " + esc(ZX.tripMode()) + " · 市内预估 " + money(s.transport_cost || 0);

    root.innerHTML = '<div class="zx-page zx-transport" data-page="transport">' +
      '<header class="pg-bar">' +
        '<div class="pg-lead"><div class="pg-title"><h2>交通</h2>' +
        '<p class="pg-sub">' + sub + "</p></div></div>" +
        '<div class="pg-acts">' +
          '<span class="pg-hint">粘贴 12306 / 机票确认短信或邮件文字，我帮你填成城际段</span>' +
          '<button class="pbtn ghost" data-act="import-sms">从确认短信导入</button>' +
          '<button class="pbtn primary" data-act="new-booking" data-kind="x">＋ 城际段</button>' +
        "</div>" +
      "</header>" +
      intercityHtml() + localHtml() +
      "</div>";

    consumeFocus(root);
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
    if (act === "import-sms") {
      ZX.api("/api/settings").then(function (s) {
        if (!s || (!s.model_set && !s.engine_ready)) {
          ZX.toast("需配置模型后可用，也可手动添加");
          return;
        }
        ZX.openChatImport();
      }).catch(function () {
        ZX.toast("需配置模型后可用，也可手动添加");
      });
      return;
    }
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
      ZX.toast("已记为实际支出 " + money(b.price));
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
    if (act === "set-day-mode") {
      busyCall(function () { return ZX.setDayMode(+btn.dataset.day, btn.dataset.mode || ""); });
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
