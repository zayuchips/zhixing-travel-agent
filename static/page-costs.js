/* 智行 · 费用页：预算、预计四拆（含城际）、实际记账、分类对照与按天列表。
 * 所有写入走 ZX.editSection("costs", ...)，不触发行程重算。
 */
(function () {
  "use strict";

  var P = { editingId: null, budgetEdit: false, armedDel: null, focusAmount: true,
            rate: { currency: "CNY", value: "", source: "fixed", at: "" },
            rateMeta: null, editRateMeta: null };

  var CATS = ["餐饮", "住宿", "交通", "门票", "购物", "其他"];
  var ROW_CATS = ["门票", "住宿", "餐饮", "交通", "购物", "其他"];
  var CURRENCIES = ["CNY", "USD", "EUR", "JPY", "HKD", "GBP", "THB", "SGD", "KRW", "MYR", "AUD"];
  var SYMBOLS = { CNY: "¥", USD: "$", EUR: "€", JPY: "JP¥", HKD: "HK$", GBP: "£", THB: "฿",
                  SGD: "S$", KRW: "₩", MYR: "RM", AUD: "A$" };

  function S() { return window.ZX.S; }
  function esc(s) { return window.ZX.esc(s); }
  function num(n) { var v = Number(n); return isNaN(v) ? 0 : v; }
  function round2(n) { return Math.round(num(n) * 100) / 100; }
  function symbolOf(cur) { return SYMBOLS[cur] || cur; }
  function rateOf(it) {
    if (!it || !it.currency || it.currency === "CNY") { return 1; }
    var r = num(it.rate);
    return r > 0 ? r : 1;
  }
  function baseOf(it) { return round2(num(it.amount) * rateOf(it)); }
  function fmtOrig(amount, cur) {
    if (!cur || cur === "CNY") { return fmtY(amount); }
    var v = round2(amount);
    return symbolOf(cur) + v.toFixed(2);
  }
  function rateSourceLabel(it) {
    if (!it || !it.currency || it.currency === "CNY") { return ""; }
    if (it.rate_source === "frankfurter") {
      return "Frankfurter" + (it.rate_at ? " " + String(it.rate_at).slice(5) : "");
    }
    return "手动";
  }
  function fmtRate(r) {
    var v = Math.round(num(r) * 1e6) / 1e6;
    return String(v);
  }
  function fxSrcText(meta) {
    if (!meta) { return ""; }
    if (meta.source === "frankfurter") { return "Frankfurter · " + (meta.at || ""); }
    if (meta.source === "manual") { return "手动"; }
    return "";
  }

  function fmtY(n) {
    var v = round2(n);
    var neg = v < 0;
    var abs = Math.abs(v);
    var text = Math.abs(abs - Math.round(abs)) < 1e-9
      ? Math.round(abs).toLocaleString("zh-CN")
      : abs.toFixed(2);
    return (neg ? "−¥" : "¥") + text;
  }
  function fmtSigned(n) {
    var v = round2(n);
    if (v === 0) { return "¥0"; }
    return (v > 0 ? "+" : "−") + fmtY(Math.abs(v)).replace("−", "");
  }

  function plan() { return S().plan || {}; }
  function hasPlan() { return !!(plan().days && plan().days.length); }
  function days() { return plan().days || []; }
  function items() { return (plan().costs && plan().costs.items) || []; }
  function dayOf(idx) {
    return days().filter(function (d) { return +d.index === +idx; })[0] || null;
  }
  function dayLabel(idx) {
    var d = dayOf(idx);
    if (!d) { return "D" + idx; }
    return "D" + d.index + (d.date ? " " + String(d.date).slice(5) : "");
  }

  function compute(p) {
    var s = p.summary || {};
    var planned = {
      ticket: num(s.ticket_cost), hotel: num(s.hotel_cost), food: num(s.food_cost),
      transport_local: num(s.transport_cost), intercity: 0,
      transport: 0, total: 0
    };
    (p.bookings || []).forEach(function (b) {
      if (b.status !== "cancelled") { planned.intercity += num(b.price); }
    });
    planned.transport = planned.transport_local + planned.intercity;
    planned.total = planned.ticket + planned.hotel + planned.food + planned.transport;

    var list = (p.costs && p.costs.items) || [];
    var byCat = { "门票": 0, "住宿": 0, "餐饮": 0, "交通": 0, "购物": 0, "其他": 0 };
    var byDay = {};
    var total = 0;
    var hasFx = false;
    list.forEach(function (it) {
      var amt = baseOf(it);
      if (it.currency && it.currency !== "CNY") { hasFx = true; }
      byCat[it.category] = round2((byCat[it.category] || 0) + amt);
      var key = it.day == null ? "none" : String(it.day);
      byDay[key] = round2((byDay[key] || 0) + amt);
      total = round2(total + amt);
    });
    var budget = (s.budget === undefined || s.budget === null || s.budget === "") ? null : num(s.budget);
    return { planned: planned, byCat: byCat, byDay: byDay, actualTotal: total, budget: budget,
             count: list.length, hasFx: hasFx };
  }

  function actualListHtml() {
    var list = items().slice();
    var dayKeys = days().map(function (d) { return d.index; });
    var groups = {};
    var hasNone = false;
    list.forEach(function (it) {
      if (it.day == null || it.day === "") { hasNone = true; groups.none = groups.none || []; groups.none.push(it); }
      else {
        var k = String(it.day);
        groups[k] = groups[k] || [];
        groups[k].push(it);
      }
    });
    var order = dayKeys.filter(function (k) { return groups[k]; }).map(String);
    if (hasNone) { order.push("none"); }

    if (!list.length) {
      return '<div class="cost-empty">还没有记账。旅途中每花一笔就记一下，右边立刻能和预算对上。</div>';
    }
    return order.map(function (key) {
      var arr = groups[key] || [];
      var subtotal = arr.reduce(function (s, it) { return s + num(it.amount); }, 0);
      var head = key === "none" ? "未指定天" : dayLabel(+key);
      return '<div class="cost-group">' +
        '<div class="cost-group-head"><span>' + esc(head) + "</span><em>小计 " + fmtY(subtotal) + "</em></div>" +
        arr.map(costRowHtml).join("") + "</div>";
    }).join("");
  }

  function costRowHtml(it) {
    var id = it.id;
    var key = it.booking_id ? "bk:" + it.booking_id : "item:" + id;
    var cur = it.currency || "CNY";
    if (P.editingId === id) {
      var dayOpts = '<option value=""' + (it.day == null ? " selected" : "") + ">未指定</option>" +
        days().map(function (d) {
          return '<option value="' + d.index + '"' + (+it.day === +d.index ? " selected" : "") + ">D" + d.index + "</option>";
        }).join("");
      var curOpts = CURRENCIES.map(function (c) {
        return "<option" + (c === cur ? " selected" : "") + ">" + c + "</option>";
      }).join("");
      var isFx = cur !== "CNY";
      return '<div class="cost-row editing" data-cost-row="' + esc(id) + '" data-focus-key="' + esc(key) + '" data-edit-row="1">' +
        '<select data-edit-f="currency" aria-label="币种">' + curOpts + "</select>" +
        '<input class="ce-amt" data-edit-f="amount" type="number" min="0" step="0.01" value="' + esc(it.amount) + '" aria-label="金额">' +
        '<select data-edit-f="category" aria-label="分类">' + CATS.map(function (c) {
          return "<option" + (c === it.category ? " selected" : "") + ">" + c + "</option>";
        }).join("") + "</select>" +
        '<select data-edit-f="day" aria-label="归属天">' + dayOpts + "</select>" +
        '<input class="ce-title" data-edit-f="title" maxlength="40" value="' + esc(it.title) + '" aria-label="名称">' +
        '<div class="fx-edit-row" data-edit-fx' + (isFx ? "" : ' style="display:none"') + '>' +
          '<span>1 <i class="fx-unit">' + esc(cur) + '</i> =</span>' +
          '<input class="fx-rate" data-edit-f="rate" type="number" step="0.000001" min="0" value="' + (isFx ? esc(fmtRate(it.rate)) : "") + '" aria-label="汇率">' +
          '<span>CNY</span>' +
          '<button type="button" class="pbtn sm ghost" data-act="fetch-rate">取汇率</button>' +
          '<span class="fx-src" data-fx-src>' + (isFx ? esc("汇率 " + fmtRate(it.rate) + " · " + rateSourceLabel(it)) : "") + "</span>" +
        "</div>" +
        '<span class="ce-ops"><button class="pbtn sm primary" data-act="save-cost" data-id="' + esc(id) + '">保存</button>' +
        '<button class="pbtn sm ghost" data-act="cancel-cost">取消</button></span>' +
        "</div>";
    }
    var badge = it.booking_id
      ? '<button class="c-bk-badge" data-act="goto-booking" data-bid="' + esc(it.booking_id) +
        '" title="去交通页查看这段预订">来自预订</button>'
      : "";
    var dayTag = it.day == null ? "未指定" : "D" + it.day;
    var amtHtml;
    if (cur !== "CNY") {
      amtHtml = '<span class="c-amt fx"><b>' + esc(fmtOrig(it.amount, cur)) + "</b>" +
        "<em>≈ " + fmtY(baseOf(it)) + "</em>" +
        "<small>汇率 " + esc(fmtRate(it.rate)) + " · " + esc(rateSourceLabel(it)) + "</small></span>";
    } else {
      amtHtml = '<span class="c-amt">' + fmtY(it.amount) + "</span>";
    }
    return '<div class="cost-row" data-cost-row="' + esc(id) + '" data-focus-key="' + esc(key) + '">' +
      '<span class="c-day">' + esc(dayTag) + "</span>" +
      '<span class="c-cat" data-cat="' + esc(it.category) + '">' + esc(it.category) + "</span>" +
      '<span class="c-title">' + badge + "<span>" + esc(it.title || it.category) + "</span></span>" +
      amtHtml +
      '<span class="c-ops">' +
        '<button class="c-icon" data-act="edit-cost" data-id="' + esc(id) + '" title="编辑这笔" aria-label="编辑这笔">✎</button>' +
        '<button class="c-icon danger' + (P.armedDel === id ? " armed" : "") + '" data-act="del-cost" data-id="' + esc(id) +
          '" title="删除这笔" aria-label="删除这笔">' + (P.armedDel === id ? "再点一次" : "🗑") + "</button>" +
      "</span></div>";
  }

  function tableHtml(c) {
    var plannedMap = { "门票": c.planned.ticket, "住宿": c.planned.hotel, "餐饮": c.planned.food, "交通": c.planned.transport };
    var rows = ROW_CATS.map(function (cat) {
      var p = plannedMap[cat];
      var a = c.byCat[cat] || 0;
      var diff = p === undefined ? null : round2(p - a);
      return '<tr><td class="ct-cat" data-cat="' + cat + '">' + cat + "</td>" +
        "<td>" + (p === undefined ? "—" : fmtY(p)) + "</td>" +
        "<td>" + fmtY(a) + "</td>" +
        "<td class=\"" + (diff !== null && diff < 0 ? "warn" : "") + "\">" +
          (diff === null ? "—" : (diff < 0 ? fmtSigned(diff) + " 超" : fmtSigned(diff))) + "</td></tr>";
    }).join("");
    return '<table class="cost-table"><thead><tr><th>分类</th><th>预计</th><th>实际</th><th>差额</th></tr></thead>' +
      "<tbody>" + rows +
      '<tr class="cost-total"><td>合计</td><td>' + fmtY(c.planned.total) + "</td><td>" + fmtY(c.actualTotal) + "</td><td>" +
      fmtSigned(c.planned.total - c.actualTotal) + "</td></tr></tbody></table>";
  }

  function cardsHtml(c) {
    var hasBudget = c.budget !== null;
    var remain = hasBudget ? round2(c.budget - c.actualTotal) : null;
    var budgetCell;
    if (P.budgetEdit) {
      budgetCell = '<div class="budget-edit"><input id="cost-budget" type="number" min="0" step="1" value="' +
        (hasBudget ? esc(c.budget) : "") + '" placeholder="留空清除预算" aria-label="总预算">' +
        '<button class="pbtn sm primary" data-act="save-budget">保存</button>' +
        '<button class="pbtn sm ghost" data-act="cancel-budget">取消</button></div>';
    } else {
      budgetCell = '<div class="cc-val">' + (hasBudget ? fmtY(c.budget) : '<span class="muted">未设</span>') +
        '<button class="c-icon" data-act="edit-budget" title="修改预算" aria-label="修改预算">✎</button></div>';
    }
    return '<div class="cost-cards">' +
      '<div class="cost-card"><span class="cc-lab">总预算</span>' + budgetCell + "</div>" +
      '<div class="cost-card"><span class="cc-lab">预计花费</span><div class="cc-val">' + fmtY(c.planned.total) +
        '</div><small>含城际 ' + fmtY(c.planned.intercity) + "</small></div>" +
      '<div class="cost-card"><span class="cc-lab">已记录</span><div class="cc-val">' + fmtY(c.actualTotal) +
        "</div><small>" + c.count + " 笔" + (c.hasFx ? " · 含外币折算" : "") + "</small></div>" +
      '<div class="cost-card' + (remain !== null && remain < 0 ? " over" : "") + '"><span class="cc-lab">剩余预算</span>' +
        '<div class="cc-val">' + (remain === null ? "—" : fmtY(remain)) + "</div>" +
        "<small>" + (remain === null ? "先设预算" : "预算 − 已记录") + "</small></div>" +
      "</div>";
  }

  function progressHtml(c) {
    if (c.budget === null) {
      return '<div class="cost-progress nobudget">未设预算 · 点「总预算」旁的 ✎ 设置</div>';
    }
    var b = c.budget;
    var pPct = b > 0 ? c.planned.total / b * 100 : 0;
    var aPct = b > 0 ? c.actualTotal / b * 100 : 0;
    var pW = Math.max(0, Math.min(100, Math.round(pPct)));
    var aW = Math.max(0, Math.min(100, Math.round(aPct)));
    var warns = [];
    if (c.planned.total > b) { warns.push('<span class="warn">预计超出预算 ' + fmtY(c.planned.total - b) + "</span>"); }
    if (c.actualTotal > b) { warns.push('<span class="warn">已超出预算 ' + fmtY(c.actualTotal - b) + "</span>"); }
    return '<div class="cost-progress">' +
      '<div class="cp-row"><span class="cp-lab">预计</span><b class="' + (pPct > 100 ? "warn" : "") + '">' +
        Math.round(pPct) + '%</b><span class="cbar"><i class="' + (pPct > 100 ? "warn" : "") +
        '" style="width:' + pW + '%"></i></span></div>' +
      '<div class="cp-row"><span class="cp-lab">已记录</span><b class="' + (aPct > 100 ? "warn" : "") + '">' +
        Math.round(aPct) + '%</b><span class="cbar"><i class="' + (aPct > 100 ? "warn" : "") +
        '" style="width:' + aW + '%"></i></span></div>' +
      (warns.length ? '<div class="cp-warns">' + warns.join("") + "</div>" : "") +
      "</div>";
  }

  function formHtml() {
    var dayOpts = '<option value="">未指定</option>' + days().map(function (d) {
      return '<option value="' + d.index + '">D' + d.index + (d.date ? " " + esc(String(d.date).slice(5)) : "") + "</option>";
    }).join("");
    var cur = (P.rate && P.rate.currency) || "CNY";
    var isFx = cur !== "CNY";
    var curOpts = CURRENCIES.map(function (c) {
      return "<option" + (c === cur ? " selected" : "") + ">" + c + "</option>";
    }).join("");
    return '<form class="cost-add" id="cost-add-form" novalidate>' +
      '<select id="cost-currency" aria-label="币种">' + curOpts + "</select>" +
      '<span class="ca-amount"><i id="cost-sym">' + esc(symbolOf(cur)) + '</i><input id="cost-amount" type="number" inputmode="decimal" min="0" step="0.01" placeholder="金额" aria-label="金额"></span>' +
      '<select id="cost-cat" aria-label="分类">' + CATS.map(function (c) {
        return "<option" + (c === "餐饮" ? " selected" : "") + ">" + c + "</option>";
      }).join("") + "</select>" +
      '<select id="cost-day" aria-label="归属天">' + dayOpts + "</select>" +
      '<input id="cost-title" maxlength="40" placeholder="名称 / 备注" aria-label="名称或备注">' +
      '<button class="pbtn primary" type="submit">记下</button>' +
      '<div class="fx-row" id="cost-fx-row"' + (isFx ? "" : " hidden") + '>' +
        '<span>1 <b id="fx-unit">' + esc(cur) + "</b> =</span>" +
        '<input id="cost-rate" type="number" step="0.000001" min="0" value="' + esc((P.rate && P.rate.value) || "") + '" placeholder="取汇率…" aria-label="汇率">' +
        '<span>CNY</span>' +
        '<button type="button" class="pbtn sm ghost" data-act="fetch-fx">取汇率</button>' +
        '<span class="fx-src" id="cost-fx-src">' + esc(fxSrcText(P.rateMeta)) + "</span>" +
      "</div>" +
      "</form>" +
      '<div class="cost-err" id="cost-err" role="alert"></div>';
  }

  var FOOT = "预计 = 行程排程估算（门票取高德人均，多数为空；住宿为估算或实时报价；市内交通公交/地铁为估算）" +
    "+ 城际票价（未取消的 booking.price）。实际 = 你手动 / 对话记录的花费，仅记账，不代表已支付或已核验。" +
    "外币花费按入账时冻结的汇率折算成人民币汇总；之后汇率变动不改旧账；预计与预算仍为人民币。";

  function csvCell(v) {
    var s = String(v == null ? "" : v);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function dayDate(idx) {
    var d = dayOf(idx);
    return d && d.date ? String(d.date).slice(0, 10) : "";
  }
  function costCsvText() {
    var rows = [["日期", "天", "分类", "名称", "原币金额", "币种", "汇率", "折合人民币", "备注", "来源"]];
    items().forEach(function (it) {
      rows.push([
        dayDate(it.day),
        it.day == null ? "未指定" : "D" + it.day,
        it.category || "其他",
        it.title || it.category || "",
        round2(it.amount),
        it.currency || "CNY",
        rateOf(it),
        baseOf(it),
        it.note || "",
        it.booking_id ? "预订" : "手动"
      ]);
    });
    return "\ufeff" + rows.map(function (r) {
      return r.map(csvCell).join(",");
    }).join("\r\n");
  }
  function exportCostsCsv() {
    var p = plan();
    var d = new Date();
    var stamp = "" + d.getFullYear() + ("0" + (d.getMonth() + 1)).slice(-2) + ("0" + d.getDate()).slice(-2);
    var name = "费用-" + (p.destination || "行程") + "-" + stamp + ".csv";
    try {
      var blob = new Blob([costCsvText()], { type: "text/csv;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { a.remove(); URL.revokeObjectURL(url); }, 400);
      ZX.toast("已导出 CSV");
    } catch (e) {
      ZX.toast("导出失败：" + e.message);
    }
  }

  function render() {
    var root = document.getElementById("tab-costs");
    if (!root) { return; }
    if (!hasPlan()) {
      root.innerHTML = '<div class="pg-empty"><p class="eyebrow">费用</p><h2>还没有行程</h2>' +
        "<p>先让智行排一份，再来这里配交通 / 记账 / 列清单。</p>" +
        '<button class="pbtn primary" data-act="go-plan">去排行程</button></div>';
      return;
    }
    var p = plan();
    var c = compute(p);
    root.innerHTML = '<div class="zx-page" data-page="costs">' +
      '<header class="pg-head"><div class="pg-title"><h2>费用</h2>' +
      '<p class="pg-sub">预算与预计按人民币口径；实际花费是你自己记的账，不代表已支付</p></div>' +
      '<div class="pg-acts"><button class="pbtn ghost" data-act="export-csv">导出 CSV</button></div></header>' +
      cardsHtml(c) + progressHtml(c) +
      '<section class="pg-card"><div class="pg-sec-head"><h3>分类对照</h3></div>' + tableHtml(c) + "</section>" +
      '<section class="pg-card"><div class="pg-sec-head"><h3>记一笔</h3></div>' + formHtml() +
        '<div class="cost-list-head">已记录（' + items().length + "）</div>" +
        actualListHtml() + "</section>" +
      '<p class="pg-foot">' + FOOT + "</p>" +
      "</div>";

    consumeFocus(root);
    if (P.budgetEdit) {
      var bi = document.getElementById("cost-budget");
      if (bi) { bi.focus(); bi.select(); }
    } else if (P.focusAmount) {
      P.focusAmount = false;
      var ai = document.getElementById("cost-amount");
      if (ai && !items().length && !P.editingId) { ai.focus(); }
    }
  }

  function consumeFocus(root) {
    var f = S().costsFocus;
    if (!f) { return; }
    S().costsFocus = null;
    var key = f.booking_id ? "bk:" + f.booking_id : (f.id ? "item:" + f.id : "");
    if (!key) { return; }
    var nodes = root.querySelectorAll("[data-focus-key]");
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].getAttribute("data-focus-key") === key) {
        try { nodes[i].scrollIntoView({ block: "center", behavior: "smooth" }); } catch (e) { nodes[i].scrollIntoView(); }
        nodes[i].classList.add("zx-flash");
        (function (n) { setTimeout(function () { n.classList.remove("zx-flash"); }, 2100); })(nodes[i]);
        break;
      }
    }
  }

  function showErr(msg) {
    var el = document.getElementById("cost-err");
    if (el) { el.textContent = msg || ""; el.style.display = msg ? "block" : "none"; }
  }

  function addCost() {
    var amountEl = document.getElementById("cost-amount");
    var catEl = document.getElementById("cost-cat");
    var dayEl = document.getElementById("cost-day");
    var titleEl = document.getElementById("cost-title");
    var curEl = document.getElementById("cost-currency");
    var rateEl = document.getElementById("cost-rate");
    if (!amountEl) { return; }
    var raw = String(amountEl.value || "").trim();
    var n = Number(raw);
    if (!raw || isNaN(n) || n <= 0) {
      showErr("金额必须是大于 0 的数字");
      amountEl.focus();
      return;
    }
    if (n > 999999) {
      showErr("金额超出上限（最多 999999）");
      amountEl.focus();
      return;
    }
    n = round2(n);
    var cur = curEl ? curEl.value : "CNY";
    var rateVal = 1, src = "fixed", ratAt = "";
    if (cur !== "CNY") {
      var rraw = String(rateEl ? rateEl.value : "").trim();
      var rn = Number(rraw);
      if (!rraw || isNaN(rn) || rn <= 0 || rn > 100000) {
        showErr("外币需要有效汇率：请输入 1 " + cur + " 兑多少 CNY");
        if (rateEl) { rateEl.focus(); }
        return;
      }
      rateVal = Math.round(rn * 1e6) / 1e6;
      var meta = (P.rateMeta && P.rateMeta.currency === cur) ? P.rateMeta : { source: "manual", at: "" };
      src = meta.source === "frankfurter" ? "frankfurter" : "manual";
      ratAt = src === "frankfurter" ? (meta.at || "") : "";
    }
    var cat = catEl ? catEl.value : "餐饮";
    var dayVal = dayEl ? dayEl.value : "";
    var title = (titleEl ? titleEl.value : "").trim().slice(0, 40) || cat;
    showErr("");
    var now = new Date();
    var at = now.getFullYear() + "-" + ("0" + (now.getMonth() + 1)).slice(-2) + "-" +
      ("0" + now.getDate()).slice(-2) + " " + ("0" + now.getHours()).slice(-2) + ":" +
      ("0" + now.getMinutes()).slice(-2);
    var item = {
      id: "c" + Date.now(), day: dayVal ? +dayVal : null, category: cat, title: title,
      amount: n, currency: cur, rate: rateVal, rate_source: src, rate_at: ratAt,
      note: "", booking_id: "", at: at
    };
    P.rate = { currency: "CNY", value: "", source: "fixed", at: "" };
    P.rateMeta = null;
    ZX.editSection("costs", function (plan) {
      plan.costs = plan.costs || { items: [] };
      plan.costs.items = plan.costs.items || [];
      plan.costs.items.push(item);
    });
    var amtTxt = fmtOrig(n, cur) + (cur !== "CNY" ? " ≈ " + fmtY(round2(n * rateVal)) : "");
    ZX.toast("已记一笔：" + cat + " " + amtTxt);
    P.focusAmount = true;
  }

  function saveBudget() {
    var el = document.getElementById("cost-budget");
    if (!el) { return; }
    var raw = String(el.value || "").trim();
    var val = null;
    if (raw !== "") {
      val = Number(raw);
      if (isNaN(val) || val < 0) { ZX.toast("预算必须是不小于 0 的数字"); el.focus(); return; }
      if (val > 99999999) { ZX.toast("预算超出上限"); el.focus(); return; }
      val = round2(val);
    }
    P.budgetEdit = false;
    ZX.editSection("costs", function (plan) {
      plan.summary = plan.summary || {};
      if (val === null) { delete plan.summary.budget; delete plan.summary.budget_ok; }
      else { plan.summary.budget = val; }
    });
    ZX.toast(val === null ? "预算已清空" : "预算已设为 " + fmtY(val));
  }

  function fetchFx(cur, input, srcEl, cb) {
    if (!cur || cur === "CNY") { return; }
    if (input) { input.value = ""; input.placeholder = "取汇率…"; }
    if (srcEl) { srcEl.textContent = "正在取汇率…"; srcEl.classList.remove("warn"); }
    ZX.api("/api/fx?currency=" + encodeURIComponent(cur)).then(function (r) {
      var rate = Number(r.rate) || 0;
      if (input) { input.value = fmtRate(rate); input.placeholder = "取汇率…"; }
      var meta = { source: "frankfurter", at: r.at || "", currency: cur };
      if (srcEl) { srcEl.textContent = "Frankfurter · " + (r.at || ""); srcEl.classList.remove("warn"); }
      if (cb) { cb(meta); }
    }).catch(function () {
      if (input) { input.value = ""; input.placeholder = "手动填写"; }
      if (srcEl) { srcEl.textContent = "没取到汇率，请手动填写"; srcEl.classList.add("warn"); }
      if (cb) { cb({ source: "manual", at: "", currency: cur }); }
    });
  }

  function saveEdit(id, row) {
    if (!row) { return; }
    var amtEl = row.querySelector('[data-edit-f="amount"]');
    var raw = String(amtEl ? amtEl.value : "").trim();
    var n = Number(raw);
    if (!raw || isNaN(n) || n <= 0) { ZX.toast("金额必须是大于 0 的数字"); if (amtEl) { amtEl.focus(); } return; }
    if (n > 999999) { ZX.toast("金额超出上限（最多 999999）"); if (amtEl) { amtEl.focus(); } return; }
    n = round2(n);
    var curEl = row.querySelector('[data-edit-f="currency"]');
    var cur = curEl ? curEl.value : "CNY";
    var rateVal = 1, src = "fixed", ratAt = "";
    if (cur !== "CNY") {
      var rateEl = row.querySelector('[data-edit-f="rate"]');
      var rraw = String(rateEl ? rateEl.value : "").trim();
      var rn = Number(rraw);
      if (!rraw || isNaN(rn) || rn <= 0 || rn > 100000) {
        ZX.toast("外币需要有效汇率：请输入 1 " + cur + " 兑多少 CNY");
        if (rateEl) { rateEl.focus(); }
        return;
      }
      rateVal = Math.round(rn * 1e6) / 1e6;
      var meta = (P.editRateMeta && P.editRateMeta.currency === cur) ? P.editRateMeta : { source: "manual", at: "" };
      src = meta.source === "frankfurter" ? "frankfurter" : "manual";
      ratAt = src === "frankfurter" ? (meta.at || "") : "";
    }
    var cat = row.querySelector('[data-edit-f="category"]').value;
    var dayRaw = row.querySelector('[data-edit-f="day"]').value;
    var title = (row.querySelector('[data-edit-f="title"]').value || "").trim().slice(0, 40) || cat;
    P.editingId = null;
    P.editRateMeta = null;
    ZX.editSection("costs", function (plan) {
      var list = (plan.costs && plan.costs.items) || [];
      var it = list.filter(function (x) { return x.id === id; })[0];
      if (!it) { return; }
      it.amount = n;
      it.currency = cur;
      it.rate = rateVal;
      it.rate_source = src;
      it.rate_at = ratAt;
      it.category = cat;
      it.day = dayRaw ? +dayRaw : null;
      it.title = title;
    });
    ZX.toast("已更新这笔账");
  }

  function onAct(act, btn) {
    var id = btn.dataset.id;
    if (act === "go-plan") { ZX.gotoTab("plan", true); return; }
    if (act === "export-csv") { exportCostsCsv(); return; }
    if (act === "edit-budget") { P.budgetEdit = true; render(); return; }
    if (act === "cancel-budget") { P.budgetEdit = false; render(); return; }
    if (act === "save-budget") { saveBudget(); return; }
    if (act === "edit-cost") {
      P.editingId = id; P.armedDel = null;
      var curItem = items().filter(function (x) { return x.id === id; })[0];
      P.editRateMeta = curItem ? {
        source: curItem.rate_source || ((curItem.currency || "CNY") === "CNY" ? "fixed" : "manual"),
        at: curItem.rate_at || "", currency: curItem.currency || "CNY"
      } : null;
      render();
      return;
    }
    if (act === "cancel-cost") { P.editingId = null; P.editRateMeta = null; render(); return; }
    if (act === "save-cost") { saveEdit(id, btn.closest(".cost-row")); return; }
    if (act === "fetch-fx") {
      var curF = (document.getElementById("cost-currency") || {}).value || "CNY";
      if (curF === "CNY") { return; }
      var rIn = document.getElementById("cost-rate");
      var sEl = document.getElementById("cost-fx-src");
      P.rate.currency = curF;
      fetchFx(curF, rIn, sEl, function (meta) {
        P.rateMeta = meta;
        P.rate.value = rIn ? rIn.value : "";
      });
      return;
    }
    if (act === "fetch-rate") {
      var rowE = btn.closest("[data-edit-row]");
      if (!rowE) { return; }
      var curE = (rowE.querySelector('[data-edit-f="currency"]') || {}).value || "CNY";
      if (curE === "CNY") { return; }
      var rInE = rowE.querySelector(".fx-rate");
      var sElE = rowE.querySelector("[data-fx-src]");
      fetchFx(curE, rInE, sElE, function (meta) { P.editRateMeta = meta; });
      return;
    }
    if (act === "del-cost") {
      if (P.armedDel === id) {
        P.armedDel = null;
        ZX.editSection("costs", function (plan) {
          plan.costs = plan.costs || { items: [] };
          plan.costs.items = plan.costs.items.filter(function (x) { return x.id !== id; });
        }, { immediate: true });
        ZX.toast("已删除这笔账");
      } else {
        P.armedDel = id;
        render();
        setTimeout(function () {
          if (P.armedDel === id) { P.armedDel = null; if (S().page === "costs") { render(); } }
        }, 3000);
      }
      return;
    }
    if (act === "goto-booking") {
      var bid = btn.dataset.bid;
      if (!bid) { return; }
      ZX.jumpTransport({ type: "booking", id: bid });
    }
  }

  P.bind = function () {
    var root = document.getElementById("tab-costs");
    if (!root || root._zxBound) { return; }
    root._zxBound = true;
    root.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-act]");
      if (btn) { onAct(btn.dataset.act, btn); }
    });
    root.addEventListener("submit", function (e) {
      if (e.target && e.target.id === "cost-add-form") {
        e.preventDefault();
        addCost();
      }
    });
    root.addEventListener("change", function (e) {
      var sel = e.target;
      if (!sel || sel.tagName !== "SELECT") { return; }
      var isAddCur = sel.id === "cost-currency";
      var isEditCur = sel.getAttribute("data-edit-f") === "currency";
      if (!isAddCur && !isEditCur) { return; }
      var cur = sel.value;
      if (isAddCur) {
        P.rate = { currency: cur, value: "", source: cur === "CNY" ? "fixed" : "manual", at: "" };
        P.rateMeta = null;
        var row = document.getElementById("cost-fx-row");
        var sym = document.getElementById("cost-sym");
        var unit = document.getElementById("fx-unit");
        var rEl = document.getElementById("cost-rate");
        var srcEl = document.getElementById("cost-fx-src");
        if (sym) { sym.textContent = symbolOf(cur); }
        if (cur === "CNY") {
          if (row) { row.hidden = true; }
          if (rEl) { rEl.value = ""; }
          if (srcEl) { srcEl.textContent = ""; srcEl.classList.remove("warn"); }
          return;
        }
        if (row) { row.hidden = false; }
        if (unit) { unit.textContent = cur; }
        if (srcEl) { srcEl.textContent = "正在取汇率…"; srcEl.classList.remove("warn"); }
        fetchFx(cur, rEl, srcEl, function (meta) {
          P.rateMeta = meta;
          P.rate.currency = cur;
          P.rate.value = rEl ? rEl.value : "";
        });
        return;
      }
      var editRow = sel.closest("[data-edit-row]");
      if (!editRow) { return; }
      var fxRow = editRow.querySelector("[data-edit-fx]");
      var rateInput = editRow.querySelector(".fx-rate");
      var srcEdit = editRow.querySelector("[data-fx-src]");
      var unitEdit = fxRow ? fxRow.querySelector(".fx-unit") : null;
      P.editRateMeta = { source: cur === "CNY" ? "fixed" : "manual", at: "", currency: cur };
      if (cur === "CNY") {
        if (fxRow) { fxRow.style.display = "none"; }
        if (rateInput) { rateInput.value = ""; }
        if (srcEdit) { srcEdit.textContent = ""; srcEdit.classList.remove("warn"); }
        return;
      }
      if (fxRow) { fxRow.style.display = ""; }
      if (unitEdit) { unitEdit.textContent = cur; }
      if (srcEdit) { srcEdit.textContent = "正在取汇率…"; srcEdit.classList.remove("warn"); }
      fetchFx(cur, rateInput, srcEdit, function (meta) { P.editRateMeta = meta; });
    });
    root.addEventListener("input", function (e) {
      var t = e.target;
      if (!t) { return; }
      if (t.id === "cost-rate") {
        var cur = (document.getElementById("cost-currency") || {}).value || "CNY";
        P.rate.currency = cur;
        P.rate.value = t.value;
        P.rateMeta = { source: "manual", at: "", currency: cur };
        var s = document.getElementById("cost-fx-src");
        if (s && cur !== "CNY") { s.textContent = "手动"; s.classList.remove("warn"); }
        return;
      }
      if (t.classList && t.classList.contains("fx-rate")) {
        var rowI = t.closest("[data-edit-row]");
        var selI = rowI ? rowI.querySelector('[data-edit-f="currency"]') : null;
        var curI = selI ? selI.value : "CNY";
        P.editRateMeta = { source: "manual", at: "", currency: curI };
        var sI = rowI ? rowI.querySelector("[data-fx-src]") : null;
        if (sI) { sI.textContent = "手动"; sI.classList.remove("warn"); }
      }
    });
    root.addEventListener("keydown", function (e) {
      var target = e.target;
      if (!target) { return; }
      if (target.id === "cost-amount" || target.id === "cost-title" || target.id === "cost-rate") {
        if (e.key === "Enter") { e.preventDefault(); addCost(); }
        return;
      }
      if (target.id === "cost-budget") {
        if (e.key === "Enter") { e.preventDefault(); saveBudget(); }
        else if (e.key === "Escape") { P.budgetEdit = false; render(); }
        return;
      }
      var row = target.closest && target.closest("[data-edit-row]");
      if (row) {
        if (e.key === "Enter" && target.tagName !== "SELECT") {
          e.preventDefault();
          saveEdit(row.dataset.costRow, row);
        } else if (e.key === "Escape") {
          P.editingId = null;
          render();
        }
      }
    });
  };

  P.render = render;

  window.ZXPages = window.ZXPages || {};
  window.ZXPages.costs = P;
})();
