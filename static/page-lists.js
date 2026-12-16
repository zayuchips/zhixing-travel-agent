/* 智行 · 清单页：行李清单 / 行前待办，按分类分组，支持勾选、负责人、增改删、一键生成。
 * 写入走 ZX.editSection("lists", ...)，不触发行程重算。
 */
(function () {
  "use strict";

  var P = {
    tab: "packing",
    lastCat: { packing: "证件", todo: "预订" },
    editingId: null,
    armedClear: false,
    generating: false,
    focusAdd: false,
    editErr: "",
    tplOpen: false,
    templates: [],
    tplLoading: false,
    tplSaving: false,
    tplArmedDel: null,
    bagForm: null,
    bagColor: "#c9762b",
    bagArmedDel: false,
    focusBag: false,
    scene: "",
    exportOpen: false,
    hideDone: false
  };
  try { P.hideDone = localStorage.getItem("zx-hide-done") === "1"; } catch (e) { P.hideDone = false; }

  var CATS = {
    packing: ["证件", "衣物", "电子", "洗护", "药品", "其他"],
    todo: ["预订", "证件", "交通", "住宿", "行程", "其他"]
  };
  var TAB_LABEL = { packing: "行李清单", todo: "行前待办" };
  var BAG_COLORS = ["#c9762b", "#2e6e8e", "#6b7f3a", "#8a5a9e", "#a8452f", "#c9a227"];
  var MAX_BAGS = 8;
  var CAT_TONE = {
    packing: { "证件": "#c9762b", "衣物": "#2e6e8e", "电子": "#6b7f3a", "洗护": "#2f8a7a", "药品": "#a8452f", "其他": "#8b7a68" },
    todo: { "预订": "#c9762b", "证件": "#2e6e8e", "交通": "#3b79c4", "住宿": "#8a5a9e", "行程": "#6b7f3a", "其他": "#8b7a68" }
  };
  function catColor(kind, cat) {
    return (CAT_TONE[kind] && CAT_TONE[kind][cat]) || "#8b7a68";
  }

  function S() { return window.ZX.S; }
  function esc(s) { return window.ZX.esc(s); }
  function plan() { return S().plan || {}; }
  function hasPlan() { return !!(plan().days && plan().days.length); }

  function listsOf(kind) {
    var l = plan().lists || {};
    return l[kind] || [];
  }

  function people() {
    var out = [], seen = {};
    function add(name) {
      name = String(name || "").trim();
      if (!name || seen[name]) { return; }
      seen[name] = 1;
      out.push(name);
    }
    (ZX.bookingsOf() || []).forEach(function (b) {
      (b.travelers || []).forEach(add);
    });
    add("我");
    return out;
  }

  function findItem(kind, id) {
    return listsOf(kind).filter(function (it) { return it.id === id; })[0] || null;
  }

  function bags() {
    var l = plan().lists || {};
    return l.bags || [];
  }
  function bagById(id) {
    return bags().filter(function (b) { return b.id === id; })[0] || null;
  }
  function kgShort(g) {
    var v = Math.round((Number(g) || 0) / 10) / 100;
    return String(v);
  }
  function fmtWeight(g) {
    g = Number(g) || 0;
    if (!g) { return ""; }
    return g >= 1000 ? (g / 1000).toFixed(1) + " kg" : g + " g";
  }
  function weightSummary() {
    var per = { un: 0 };
    bags().forEach(function (b) { per[b.id] = 0; });
    var total = 0;
    listsOf("packing").forEach(function (it) {
      var w = (Number(it.weight_g) || 0) * (Number(it.qty) || 1);
      total += w;
      var bid = it.bag_id || "";
      if (per[bid] !== undefined) { per[bid] += w; }
      else { per.un += w; }
    });
    return { per: per, total: total };
  }
  function unbaggedCount() {
    return listsOf("packing").filter(function (it) {
      return !it.bag_id || !bagById(it.bag_id);
    }).length;
  }

  function pct(done, total) { return total ? Math.round(done / total * 100) : 0; }

  function progressOf(kind) {
    var arr = listsOf(kind);
    var done = arr.filter(function (x) { return x.done; }).length;
    return { total: arr.length, done: done, pct: pct(done, arr.length) };
  }

  function iconEdit() {
    return '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4l10.5-10.5-4-4L4 16v4z"></path><path d="M13 6.5l4 4"></path></svg>';
  }
  function iconTrash() {
    return '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13"></path><path d="M10 11v5M14 11v5"></path></svg>';
  }

  function checkMark(done) {
    return done
      ? '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.2 4.2L19 7"/></svg>'
      : "";
  }

  function assigneeOptions(current) {
    var opts = people();
    var cur = String(current || "").trim();
    var extra = (cur && opts.indexOf(cur) < 0) ? cur : "";
    var html = '<option value=""' + (!cur ? " selected" : "") + ">未指定</option>";
    opts.concat(extra ? [extra] : []).forEach(function (p) {
      html += '<option value="' + esc(p) + '"' + (p === cur ? " selected" : "") + ">" + esc(p) + "</option>";
    });
    return html;
  }

  function rowHtml(it, kind) {
    var id = esc(it.id || "");
    var editing = P.editingId === it.id;
    if (editing) {
      var extra = '<label class="li-qty-edit"><span>×</span><input class="li-edit-qty" type="number" min="1" max="99" value="' +
        (it.qty || 1) + '" aria-label="数量"></label>';
      if (kind === "packing") {
        var bagOpts = '<option value="">未分箱</option>' + bags().map(function (b) {
          return '<option value="' + esc(b.id) + '"' + (b.id === it.bag_id ? " selected" : "") + ">" + esc(b.name) + "</option>";
        }).join("");
        extra += '<label>箱包<select class="li-edit-bag" aria-label="箱包">' + bagOpts + "</select></label>" +
          '<label>单件重量(g)<input class="li-edit-weight" type="number" min="0" max="50000" step="1" value="' +
            esc(it.weight_g ? it.weight_g : "") + '" aria-label="单件重量克"></label>';
      }
      return '<div class="li-row editing' + (it.done ? " done" : "") + '" data-id="' + id + '" data-edit-row="1">' +
        '<span class="li-check static">' + checkMark(it.done) + "</span>" +
        '<input class="li-edit-text" maxlength="60" value="' + esc(it.text) + '" aria-label="条目内容">' +
        '<div class="li-edit-extra">' + extra + "</div>" +
        '<div class="li-edit-ops">' +
          '<button class="pbtn sm primary" data-act="save-edit" data-id="' + id + '">保存</button>' +
          '<button class="pbtn sm ghost" data-act="cancel-edit">取消</button>' +
        "</div></div>";
    }
    var meta = "";
    if (kind === "packing") {
      if ((Number(it.weight_g) || 0) > 0) {
        meta += '<span class="li-weight" title="单件重量">' + esc(fmtWeight(it.weight_g)) + "</span>";
      }
      var bag = bagById(it.bag_id);
      if (bag) {
        meta += '<span class="li-bag"><i style="background:' + esc(bag.color) + '"></i>' + esc(bag.name) + "</span>";
      }
    }
    if (it.auto) {
      meta += '<span class="li-auto" title="按天数、天气与行程生成的初稿">推荐</span>';
    }
    meta += '<select class="li-assignee" data-assign="' + id + '" aria-label="负责人">' + assigneeOptions(it.assignee) + "</select>";

    return '<div class="li-row' + (it.done ? " done" : "") + '" data-id="' + id + '" data-focus-key="item:' + id + '">' +
      '<button class="li-check" data-act="toggle" data-id="' + id + '" role="checkbox" aria-checked="' +
        (it.done ? "true" : "false") + '" title="' + (it.done ? "取消勾选" : "勾选为已备") + '">' + checkMark(it.done) + "</button>" +
      '<div class="li-main">' +
        '<div class="li-top">' +
          '<span class="li-text" data-act="edit" data-id="' + id + '" title="点击修改">' + esc(it.text) + "</span>" +
          ((it.qty || 1) > 1 ? '<span class="li-qty">×' + (it.qty || 1) + "</span>" : "") +
        "</div>" +
        '<div class="li-meta">' + meta + "</div>" +
      "</div>" +
      '<div class="li-side">' +
        '<button class="li-edit" data-act="edit" data-id="' + id + '" title="编辑" aria-label="编辑">' + iconEdit() + '</button>' +
        '<button class="li-del" data-act="del" data-id="' + id + '" title="删除" aria-label="删除">' + iconTrash() + '</button>' +
      "</div></div>";
  }

  function groupsHtml(kind) {
    var arr = listsOf(kind);
    if (!arr.length) {
      var msg = kind === "packing"
        ? "还没有行李清单。点「智能生成初稿」，按天数、天气和行程先列一份。"
        : "还没有行前待办。可以生成「未订交通 / 未订住宿」等待办。";
      return '<div class="lists-empty"><p>' + msg + "</p>" +
        '<button class="pbtn primary" data-act="generate"' + (P.generating ? " disabled" : "") + ">" +
        (P.generating ? "生成中…" : "智能生成初稿") + "</button></div>";
    }
    var html = CATS[kind].map(function (cat) {
      var all = arr.filter(function (it) { return (it.cat || "其他") === cat; });
      if (!all.length) { return ""; }
      var visible = P.hideDone ? all.filter(function (x) { return !x.done; }) : all;
      if (!visible.length) { return ""; }
      var done = all.filter(function (x) { return x.done; }).length;
      return '<section class="li-group" data-cat="' + cat + '">' +
        '<div class="li-group-head">' +
          '<span class="lg-name"><i class="cat-dot" style="background:' + catColor(kind, cat) + '"></i><b>' + cat + "</b></span>" +
          '<span class="lg-count">' + done + "/" + all.length + "</span>" +
        "</div>" +
        '<div class="li-group-body">' + visible.map(function (it) { return rowHtml(it, kind); }).join("") + "</div>" +
        "</section>";
    }).join("");
    if (!html && P.hideDone) {
      html = '<div class="lists-empty"><p>已备项都隐藏了（共 ' + arr.length +
        " 项）。取消勾选「隐藏已备」查看。</p></div>";
    }
    return html;
  }

  function tplPanelHtml(kind) {
    var list = P.templates || [];
    var rows;
    if (P.tplLoading) {
      rows = '<div class="tpl-empty">正在加载模板…</div>';
    } else if (!list.length) {
      rows = '<div class="tpl-empty">还没有模板。把一份整理好的清单存成模板，下次一键套用</div>';
    } else {
      rows = list.map(function (t) {
        var n = (t.count != null) ? t.count : ((t.items || []).length);
        return '<div class="tpl-row">' +
          '<span class="tpl-name">' + esc(t.name) + "（" + n + " 项）</span>" +
          '<button class="pbtn sm" data-act="tpl-apply" data-id="' + esc(t.id) + '">套用</button>' +
          '<button class="pbtn sm ghost danger" data-act="tpl-del" data-id="' + esc(t.id) + '">' +
            (P.tplArmedDel === t.id ? "再点一次删除" : "删除") + "</button>" +
          "</div>";
      }).join("");
    }
    var foot;
    if (P.tplSaving) {
      foot = '<div class="tpl-save-row">' +
        '<input id="tpl-name" maxlength="20" placeholder="模板名（1–20 字）" autocomplete="off" aria-label="模板名称">' +
        '<button class="pbtn sm primary" data-act="tpl-save-ok">保存</button>' +
        '<button class="pbtn sm ghost" data-act="tpl-save-cancel">取消</button>' +
        "</div>";
    } else {
      foot = '<button class="pbtn sm ghost" data-act="tpl-save-start">＋ 把当前清单存为模板</button>';
    }
    return '<div class="tpl-panel" data-tpl-panel>' +
      '<div class="tpl-head"><b>' + TAB_LABEL[kind] + "模板</b>" +
      "<small>只保存条目与分类 / 数量 / 克重，不含勾选态</small></div>" +
      rows + '<div class="tpl-foot">' + foot + "</div></div>";
  }

  function bagFormHtml() {
    if (!P.bagForm) { return ""; }
    var editing = P.bagForm.mode === "edit" ? bagById(P.bagForm.id) : null;
    if (P.bagForm.mode === "edit" && !editing) {
      P.bagForm = null;
      return "";
    }
    var name = editing ? editing.name : "";
    var lim = editing && editing.limit_g ? kgShort(editing.limit_g) : "";
    var curColor = P.bagColor || BAG_COLORS[0];
    return '<div class="bag-form" data-bag-form>' +
      '<div class="bag-form-title">' + (editing ? "编辑箱包" : "新箱包") + "</div>" +
      '<input id="bag-name" maxlength="20" placeholder="箱包名称（1–20 字）" value="' + esc(name) + '" autocomplete="off" aria-label="箱包名称">' +
      '<input id="bag-limit" type="number" min="0.5" max="50" step="0.1" placeholder="限重 kg（可空 = 不限）" value="' + esc(lim) + '" aria-label="限重 kg">' +
      '<div class="bag-form-row"><span class="bag-colors">' + BAG_COLORS.map(function (c, i) {
        return '<button type="button" class="bag-color' + (c === curColor ? " on" : "") +
          '" data-act="bag-color" data-color="' + c + '" style="background:' + c + '" aria-label="预设颜色 ' + (i + 1) + '"></button>';
      }).join("") + "</span></div>" +
      '<div class="bag-form-ops">' +
        '<button class="pbtn sm primary" data-act="bag-save">保存</button>' +
        '<button class="pbtn sm ghost" data-act="bag-cancel">取消</button>' +
        (editing ? '<button class="pbtn sm ghost danger" data-act="bag-del">' +
          (P.bagArmedDel ? "再点一次删除" : "删除箱包") + "</button>" : "") +
      "</div></div>";
  }

  function bagsRailHtml() {
    if (P.tab !== "packing") { return ""; }
    var bs = bags();
    var ws = weightSummary();
    var cards = bs.map(function (b) {
      var used = ws.per[b.id] || 0;
      var over = b.limit_g > 0 && used > b.limit_g;
      var cnt = listsOf("packing").filter(function (it) { return it.bag_id === b.id; }).length;
      var pctUsed = b.limit_g > 0 ? Math.min(100, Math.round(used / b.limit_g * 100)) : 0;
      var sub = b.limit_g > 0
        ? (over ? "超 " + kgShort(used - b.limit_g) + " kg" : "还剩 " + kgShort(b.limit_g - used) + " kg")
        : "不限重";
      return '<button class="bag-card' + (over ? " over" : "") + '" data-act="edit-bag" data-id="' +
        esc(b.id) + '" title="点一下编辑箱包">' +
        '<span class="bag-card-top"><i style="background:' + esc(b.color) + '"></i>' +
          '<span class="bag-name">' + esc(b.name) + '</span><span class="bag-cnt">' + cnt + " 件</span></span>" +
        '<span class="bag-nums"><b>' + kgShort(used) + " kg</b>" +
          (b.limit_g > 0 ? "<span>/ " + kgShort(b.limit_g) + " kg</span>" : "") + "</span>" +
        (b.limit_g > 0 ? '<span class="bag-bar"><i style="width:' + pctUsed + '%"></i></span>' : "") +
        '<span class="bag-sub' + (over ? " warn" : "") + '">' + sub + "</span>" +
      "</button>";
    }).join("");
    var addBtn = bs.length >= MAX_BAGS ? "" : '<button class="bag-add" data-act="new-bag">＋ 添加箱包</button>';
    return '<aside class="bags-rail" data-bags-rail>' +
      '<div class="bags-head"><b>箱包</b><span class="bags-sum">合计 ' + kgShort(ws.total) +
        " kg · 未分箱 " + unbaggedCount() + " 件 " + kgShort(ws.per.un || 0) + " kg</span></div>" +
      '<div class="bag-list">' + (cards || '<div class="bags-empty">还没有箱包。加一个，把行李按箱分一分，顺便看重量。</div>') + "</div>" +
      bagFormHtml() + addBtn +
      '<p class="bags-tip">重量 = 单件克重 × 数量，缺省 0 不计；已备项也计入。</p>' +
    "</aside>";
  }

  /* ---------------- B8：导出、场景与隐藏已备 ---------------- */
  function exportPanelHtml() {
    return '<div class="export-panel">' +
      '<span class="ex-lab">导出当前' + (P.tab === "packing" ? "行李清单" : "行前待办") + "</span>" +
      '<button class="pbtn sm ghost" data-act="export-print">打印</button>' +
      '<button class="pbtn sm ghost" data-act="export-md">下载 Markdown</button>' +
      '<button class="pbtn sm ghost" data-act="export-csv">下载 CSV</button>' +
      "</div>";
  }

  function listTitle() {
    var p = plan();
    var n = p.days_count || (p.days || []).length || 1;
    return "智行 · " + (p.destination || "行程") + " " + n + " 天 · " + TAB_LABEL[P.tab];
  }
  function stamp() {
    var d = new Date();
    return "" + d.getFullYear() + ("0" + (d.getMonth() + 1)).slice(-2) + ("0" + d.getDate()).slice(-2);
  }
  function fileBase() {
    return "清单-" + (plan().destination || "行程") + "-" + (P.tab === "packing" ? "行李" : "待办") + "-" + stamp();
  }
  function csvCell(v) {
    var s = String(v == null ? "" : v);
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function download(name, text, mime) {
    try {
      var blob = new Blob([text], { type: mime || "text/plain;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { a.remove(); URL.revokeObjectURL(url); }, 400);
    } catch (e) {
      ZX.toast("下载失败：" + e.message);
    }
  }
  function grouped(kind) {
    var arr = listsOf(kind);
    return CATS[kind].map(function (cat) {
      return { cat: cat, items: arr.filter(function (it) { return (it.cat || "其他") === cat; }) };
    }).filter(function (g) { return g.items.length; });
  }
  function printHtml() {
    var list = grouped(P.tab), pg = progressOf(P.tab);
    var body = list.map(function (g) {
      var done = g.items.filter(function (x) { return x.done; }).length;
      return "<h2>" + ZX.esc(g.cat) + "（" + done + "/" + g.items.length + "）</h2>" +
        g.items.map(function (it) {
          return '<div class="pl-item"><span class="pl-box">' + (it.done ? "☑" : "☐") + "</span>" +
            "<span>" + ZX.esc(it.text) + ((it.qty || 1) > 1 ? " ×" + it.qty : "") +
            (it.assignee ? "（负责人：" + ZX.esc(it.assignee) + "）" : "") + "</span></div>";
        }).join("");
    }).join("");
    return "<h1>" + ZX.esc(listTitle()) + '</h1><p class="pl-prog">已备 ' + pg.done + "/" + pg.total +
      " · " + pg.pct + "%</p>" + body;
  }
  function printList() {
    var old = document.getElementById("lists-print");
    if (old) { old.remove(); }
    var wrap = document.createElement("div");
    wrap.id = "lists-print";
    wrap.innerHTML = printHtml();
    document.body.appendChild(wrap);
    document.body.classList.add("printing-list");
    function cleanup() {
      document.body.classList.remove("printing-list");
      var el = document.getElementById("lists-print");
      if (el) { el.remove(); }
    }
    try {
      window.print();
    } catch (e) {
      cleanup();
      ZX.toast("打印没打开，请改用下载 Markdown");
      return;
    }
    window.addEventListener("afterprint", function onA() {
      window.removeEventListener("afterprint", onA);
      cleanup();
    });
  }
  function mdText() {
    var pg = progressOf(P.tab);
    var lines = ["# " + listTitle(), "", "已备 " + pg.done + "/" + pg.total + "（" + pg.pct + "%）", ""];
    grouped(P.tab).forEach(function (g) {
      var done = g.items.filter(function (x) { return x.done; }).length;
      lines.push("## " + g.cat + "（" + done + "/" + g.items.length + "）");
      g.items.forEach(function (it) {
        var meta = ["×" + (it.qty || 1)];
        if (it.assignee) { meta.push("负责人：" + it.assignee); }
        lines.push("- [" + (it.done ? "x" : " ") + "] " + it.text + "（" + meta.join("，") + "）");
      });
      lines.push("");
    });
    return lines.join("\r\n");
  }
  function csvText() {
    var rows = [["分类", "条目", "数量", "已备", "负责人", "备注", "来源"]];
    listsOf(P.tab).forEach(function (it) {
      rows.push([it.cat || "其他", it.text, it.qty || 1, it.done ? "是" : "否",
                 it.assignee || "", it.note || "", it.auto ? "推荐" : "手动"]);
    });
    return "\ufeff" + rows.map(function (r) {
      return r.map(csvCell).join(",");
    }).join("\r\n");
  }
  function downloadMd() {
    P.exportOpen = false;
    render();
    download(fileBase() + ".md", mdText(), "text/markdown;charset=utf-8");
    ZX.toast("已下载 Markdown");
  }
  function downloadCsv() {
    P.exportOpen = false;
    render();
    download(fileBase() + ".csv", csvText(), "text/csv;charset=utf-8");
    ZX.toast("已下载 CSV");
  }

  function render() {
    var root = document.getElementById("tab-lists");
    if (!root) { return; }
    if (!hasPlan()) {
      root.innerHTML = '<div class="pg-empty"><p class="eyebrow">清单</p><h2>还没有行程</h2>' +
        "<p>先让智行排一份，再来这里配交通 / 记账 / 列清单。</p>" +
        '<button class="pbtn primary" data-act="go-plan">去排行程</button></div>';
      return;
    }
    var kind = P.tab;
    var pg = progressOf(kind);
    var pp = progressOf("packing"), tp = progressOf("todo");
    var cats = CATS[kind];
    var curCat = P.lastCat[kind] || cats[0];
    var hiddenCount = listsOf(kind).filter(function (x) { return x.done; }).length;
    var sceneOpts = [["", "按行程智能生成"], ["海边", "海边"], ["爬山", "爬山"],
                     ["亲子", "亲子"], ["商务", "商务"]].map(function (o) {
      return '<option value="' + o[0] + '"' + (P.scene === o[0] ? " selected" : "") + ">" + o[1] + "</option>";
    }).join("");

    root.innerHTML = '<div class="zx-page zx-lists" data-page="lists">' +
      '<header class="pg-bar">' +
        '<div class="pg-lead">' +
          "<h2>清单</h2>" +
          '<div class="lists-tabs" role="tablist" aria-label="清单类型">' +
            '<button class="ltab' + (kind === "packing" ? " on" : "") + '" role="tab" aria-selected="' +
              (kind === "packing" ? "true" : "false") + '" data-act="switch-tab" data-tab="packing">行李清单 <i>' +
              pp.done + "/" + pp.total + "</i></button>" +
            '<button class="ltab' + (kind === "todo" ? " on" : "") + '" role="tab" aria-selected="' +
              (kind === "todo" ? "true" : "false") + '" data-act="switch-tab" data-tab="todo">行前待办 <i>' +
              tp.done + "/" + tp.total + "</i></button>" +
          "</div>" +
        "</div>" +
        '<div class="pg-acts">' +
          '<select id="lists-scene" class="lists-scene" aria-label="生成场景">' + sceneOpts + "</select>" +
          '<button class="pbtn ghost" data-act="tpl-toggle">模板 ▾</button>' +
          '<button class="pbtn ghost" data-act="export-toggle">导出 ▾</button>' +
          '<button class="pbtn ghost" data-act="clear-done">' + (P.armedClear ? "再点一次清空" : "清空已完成") + "</button>" +
          '<button class="pbtn primary" data-act="generate"' + (P.generating ? " disabled" : "") + ">" +
            (P.generating ? "生成中…" : "智能生成初稿") + "</button>" +
        "</div>" +
      "</header>" +
      (P.exportOpen ? exportPanelHtml() : "") +
      (P.tplOpen ? tplPanelHtml(kind) : "") +
      '<div class="lists-toolbar">' +
        '<div class="lp-sum"><span>已备 <b>' + pg.done + "/" + pg.total + "</b> · " + pg.pct + "%</span>" +
          '<span class="lists-progress" aria-hidden="true"><i style="width:' + pg.pct + '%"></i></span></div>' +
        '<label class="hide-done"><input type="checkbox" id="lists-hide-done"' + (P.hideDone ? " checked" : "") +
          "> 隐藏已备" +
          (P.hideDone && hiddenCount ? '<span class="hide-n">已隐藏 ' + hiddenCount + " 项</span>" : "") +
        "</label>" +
      "</div>" +
      '<div class="lists-layout' + (kind === "packing" ? "" : " solo") + '">' +
        '<div class="lists-main">' +
          '<form class="lists-add" id="lists-add-form" novalidate>' +
            '<span class="ca-lab">快速添加</span>' +
            '<input id="lists-add-text" maxlength="60" placeholder="添加一项，回车保存" autocomplete="off" aria-label="添加一项">' +
            '<select id="lists-add-cat" aria-label="分类">' + cats.map(function (c) {
              return "<option" + (c === curCat ? " selected" : "") + ">" + c + "</option>";
            }).join("") + "</select>" +
            '<button class="pbtn primary sm" type="submit">添加</button>' +
          "</form>" +
          '<div class="li-board" data-kind="' + kind + '">' + groupsHtml(kind) + "</div>" +
        "</div>" +
        bagsRailHtml() +
      "</div>" +
      '<p class="pg-foot">带「推荐」的是按天数、天气与行程生成的初稿，可改可删；' +
      "清单只做提醒，不联网核验证件 / 票务，也不代表已预订任何服务。重量按全部条目估算（含已备），" +
      "单件克重 × 数量，缺省 0 不估算。</p>" +
      "</div>";

    if (P.focusBag) {
      P.focusBag = false;
      var bn = document.getElementById("bag-name");
      if (bn) { bn.focus(); bn.select(); }
    } else if (P.tplSaving) {
      var tn = document.getElementById("tpl-name");
      if (tn) { tn.focus(); }
    } else if (P.editingId) {
      var input = root.querySelector(".li-edit-text");
      if (input) { input.focus(); input.select(); }
    } else if (P.focusAdd) {
      P.focusAdd = false;
      var addEl = document.getElementById("lists-add-text");
      if (addEl) { addEl.focus(); }
    }
  }

  function currentCat() {
    var sel = document.getElementById("lists-add-cat");
    return sel ? sel.value : (P.lastCat[P.tab] || CATS[P.tab][0]);
  }

  function addItem() {
    var input = document.getElementById("lists-add-text");
    if (!input) { return; }
    var text = String(input.value || "").trim();
    if (!text) { return; }
    text = text.slice(0, 60);
    var kind = P.tab;
    var cat = currentCat();
    P.lastCat[kind] = cat;
    var dup = listsOf(kind).filter(function (it) { return it.text === text; })[0];
    if (dup) {
      ZX.toast("已经有这一项了");
      P.focusAdd = true;
      render();
      var node = document.querySelector('#tab-lists [data-id="' + (window.CSS && CSS.escape ? CSS.escape(dup.id) : dup.id) + '"]');
      if (node) {
        try { node.scrollIntoView({ block: "center" }); } catch (e) { /* 忽略 */ }
        node.classList.add("zx-flash");
        setTimeout(function () { node.classList.remove("zx-flash"); }, 1600);
      }
      return;
    }
    var id = (kind === "packing" ? "p" : "t") + Date.now();
    ZX.editSection("lists", function (plan) {
      plan.lists = plan.lists || { packing: [], todo: [] };
      plan.lists[kind] = plan.lists[kind] || [];
      plan.lists[kind].push({
        id: id, text: text, cat: cat, qty: 1, assignee: "", done: false, note: "", auto: false
      });
    });
    P.focusAdd = true;
    ZX.toast("已加入：" + text);
  }

  function saveEdit(id) {
    var root = document.getElementById("tab-lists");
    var row = root && root.querySelector('.li-row[data-id="' + id + '"]');
    if (!row) { return; }
    var textEl = row.querySelector(".li-edit-text");
    var qtyEl = row.querySelector(".li-edit-qty");
    var text = String(textEl ? textEl.value : "").trim().slice(0, 60);
    if (!text) { ZX.toast("清单内容不能为空"); if (textEl) { textEl.focus(); } return; }
    var qty = parseInt(qtyEl ? qtyEl.value : "1", 10);
    if (isNaN(qty) || qty < 1) { qty = 1; }
    if (qty > 99) { qty = 99; }
    var kind = P.tab;
    var dup = listsOf(kind).filter(function (it) { return it.id !== id && it.text === text; })[0];
    if (dup) { ZX.toast("已经有这一项了"); if (textEl) { textEl.focus(); } return; }
    var bagId = "", weightG = 0;
    if (kind === "packing") {
      var bagEl = row.querySelector(".li-edit-bag");
      var wEl = row.querySelector(".li-edit-weight");
      bagId = bagEl ? bagEl.value : "";
      var wraw = String(wEl ? wEl.value : "").trim();
      if (wraw !== "") {
        var wn = Number(wraw);
        if (isNaN(wn) || wn < 0 || wn > 50000 || Math.round(wn) !== wn) {
          ZX.toast("单件重量需为 0–50000 的整数克");
          if (wEl) { wEl.focus(); }
          return;
        }
        weightG = Math.round(wn);
      }
    }
    P.editingId = null;
    ZX.editSection("lists", function (plan) {
      var arr = (plan.lists && plan.lists[kind]) || [];
      var it = arr.filter(function (x) { return x.id === id; })[0];
      if (!it) { return; }
      it.text = text;
      it.qty = qty;
      it.auto = false;
      if (kind === "packing") {
        it.bag_id = bagId;
        it.weight_g = weightG;
      }
    });
  }

  function generate() {
    if (P.generating || !S().tripId) { return; }
    P.generating = true;
    render();
    ZX.api("/api/trips/" + S().tripId + "/lists/generate", {
      method: "POST",
      body: { kind: P.tab, tags: P.scene ? [P.scene] : [], travelers: [] }
    }).then(function (r) {
      P.generating = false;
      if (r && r.plan) {
        if (typeof ZX.pushHist === "function") { ZX.pushHist(); }
        S().plan = r.plan;
        S().plan.__tripId = S().tripId;
        var t = ZX.hmNow();
        S().lastSaved = t;
        ZX.setSaveState("已保存 " + t);
      }
      ZX.renderAll(true);
      ZX.toast((r && r.message) || "已生成初稿");
    }).catch(function (e) {
      P.generating = false;
      render();
      ZX.toast("生成失败：" + e.message);
    });
  }

  function loadTemplates() {
    P.tplLoading = true;
    var kindAt = P.tab;
    ZX.api("/api/list-templates?kind=" + encodeURIComponent(kindAt)).then(function (r) {
      P.tplLoading = false;
      if (P.tab !== kindAt) { return; }
      P.templates = (r && r.templates) || [];
      render();
    }).catch(function (e) {
      P.tplLoading = false;
      render();
      ZX.toast("模板加载失败：" + e.message);
    });
  }

  function saveTemplate() {
    var nameEl = document.getElementById("tpl-name");
    var raw = String(nameEl ? nameEl.value : "").trim();
    if (!raw || raw.length > 20) {
      ZX.toast("模板名称需为 1–20 个字");
      if (nameEl) { nameEl.focus(); }
      return;
    }
    var kind = P.tab;
    ZX.api("/api/trips/" + S().tripId + "/lists/templates", {
      method: "POST", body: { name: raw, kind: kind }
    }).then(function (r) {
      P.tplSaving = false;
      var cnt = (r.template && r.template.count) || 0;
      ZX.toast(r.updated ? "已更新模板「" + raw + "」" : "已存为模板「" + raw + "」，共 " + cnt + " 项");
      loadTemplates();
      render();
    }).catch(function (e) {
      ZX.toast("保存模板失败：" + e.message);
    });
  }

  function applyTemplate(templateId) {
    ZX.api("/api/trips/" + S().tripId + "/lists/apply-template", {
      method: "POST", body: { template_id: +templateId }
    }).then(function (r) {
      if (r && r.plan) {
        ZX.pushHist();
        S().plan = r.plan;
        S().plan.__tripId = S().tripId;
        var t = ZX.hmNow();
        S().lastSaved = t;
        ZX.setSaveState("已保存 " + t);
      }
      P.tplOpen = false;
      P.tplArmedDel = null;
      ZX.renderAll(true);
      ZX.toast(r.message || ("已加入 " + (r.added || 0) + " 项，跳过重复 " + (r.skipped || 0) + " 项"));
    }).catch(function (e) {
      ZX.toast("套用模板失败：" + e.message);
    });
  }

  function deleteTemplate(templateId) {
    ZX.api("/api/list-templates/" + templateId, { method: "DELETE" }).then(function () {
      P.tplArmedDel = null;
      ZX.toast("已删除模板");
      loadTemplates();
      render();
    }).catch(function (e) {
      ZX.toast("删除模板失败：" + e.message);
    });
  }

  function saveBag() {
    var nameEl = document.getElementById("bag-name");
    var limEl = document.getElementById("bag-limit");
    var name = String(nameEl ? nameEl.value : "").trim().slice(0, 20);
    if (!name) { ZX.toast("箱包名称不能为空"); if (nameEl) { nameEl.focus(); } return; }
    var mode = P.bagForm ? P.bagForm.mode : "new";
    var editing = mode === "edit" ? bagById(P.bagForm.id) : null;
    if (bags().some(function (b) { return b.name === name && (!editing || b.id !== editing.id); })) {
      ZX.toast("已经有同名箱包了");
      if (nameEl) { nameEl.focus(); }
      return;
    }
    var limRaw = String(limEl ? limEl.value : "").trim();
    var limitG = 0;
    if (limRaw !== "") {
      var kg = Number(limRaw);
      if (isNaN(kg) || kg < 0.5 || kg > 50) {
        ZX.toast("限重请填 0.5–50 kg（留空表示不限重）");
        if (limEl) { limEl.focus(); }
        return;
      }
      limitG = Math.round(kg * 1000);
    }
    var color = P.bagColor || BAG_COLORS[0];
    var editId = editing ? editing.id : null;
    P.bagForm = null;
    P.bagArmedDel = false;
    ZX.editSection("lists", function (plan) {
      plan.lists = plan.lists || { packing: [], todo: [], bags: [] };
      plan.lists.bags = plan.lists.bags || [];
      if (mode === "edit") {
        var b = plan.lists.bags.filter(function (x) { return x.id === editId; })[0];
        if (b) { b.name = name; b.limit_g = limitG; b.color = color; }
      } else {
        plan.lists.bags.push({ id: "b" + Date.now(), name: name, limit_g: limitG, color: color });
      }
    });
    ZX.toast(mode === "edit" ? "箱包已更新" : "已添加箱包「" + name + "」");
  }

  function removeBag() {
    if (!P.bagForm || P.bagForm.mode !== "edit") { return; }
    var bid = P.bagForm.id;
    P.bagForm = null;
    P.bagArmedDel = false;
    ZX.editSection("lists", function (plan) {
      plan.lists = plan.lists || { packing: [], todo: [], bags: [] };
      plan.lists.bags = (plan.lists.bags || []).filter(function (b) { return b.id !== bid; });
      (plan.lists.packing || []).forEach(function (it) {
        if (it.bag_id === bid) { it.bag_id = ""; }
      });
    });
    ZX.toast("已删除箱包，条目回到未分箱");
  }

  function onAct(act, btn) {
    var id = btn.dataset.id;
    var kind = P.tab;
    if (act === "go-plan") { ZX.gotoTab("plan", true); return; }
    if (act === "switch-tab") {
      P.tab = btn.dataset.tab;
      P.editingId = null;
      P.armedClear = false;
      P.tplOpen = false;
      P.tplSaving = false;
      P.templates = [];
      P.tplArmedDel = null;
      P.bagForm = null;
      P.bagArmedDel = false;
      render();
      return;
    }
    if (act === "generate") { generate(); return; }
    if (act === "export-toggle") {
      P.exportOpen = !P.exportOpen;
      P.tplOpen = false;
      render();
      return;
    }
    if (act === "export-print") {
      P.exportOpen = false;
      render();
      printList();
      return;
    }
    if (act === "export-md") { downloadMd(); return; }
    if (act === "export-csv") { downloadCsv(); return; }
    if (act === "tpl-toggle") {
      P.tplOpen = !P.tplOpen;
      if (P.tplOpen) {
        P.tplSaving = false;
        P.tplArmedDel = null;
        P.templates = [];
        render();
        loadTemplates();
      } else {
        render();
      }
      return;
    }
    if (act === "tpl-save-start") { P.tplSaving = true; P.tplArmedDel = null; render(); return; }
    if (act === "tpl-save-cancel") { P.tplSaving = false; render(); return; }
    if (act === "tpl-save-ok") { saveTemplate(); return; }
    if (act === "tpl-apply") { applyTemplate(id); return; }
    if (act === "tpl-del") {
      if (!id) { return; }
      if (P.tplArmedDel === +id || P.tplArmedDel === id) {
        deleteTemplate(+id);
      } else {
        P.tplArmedDel = +id;
        render();
        setTimeout(function () {
          var armed = P.tplArmedDel;
          if (armed !== null && String(armed) === String(id)) {
            P.tplArmedDel = null;
            if (S().page === "lists") { render(); }
          }
        }, 3000);
      }
      return;
    }
    if (act === "new-bag") {
      if (bags().length >= MAX_BAGS) { ZX.toast("最多 " + MAX_BAGS + " 个箱包"); return; }
      P.bagForm = { mode: "new" };
      P.bagColor = BAG_COLORS[0];
      P.bagArmedDel = false;
      P.focusBag = true;
      render();
      return;
    }
    if (act === "edit-bag") {
      var bag = bagById(id);
      if (!bag) { return; }
      P.bagForm = { mode: "edit", id: id };
      P.bagColor = bag.color || BAG_COLORS[0];
      P.bagArmedDel = false;
      P.focusBag = true;
      render();
      return;
    }
    if (act === "bag-color") {
      P.bagColor = btn.dataset.color || BAG_COLORS[0];
      var box = btn.closest("[data-bag-form]");
      if (box) {
        box.querySelectorAll(".bag-color").forEach(function (x) { x.classList.toggle("on", x === btn); });
      }
      return;
    }
    if (act === "bag-cancel") { P.bagForm = null; P.bagArmedDel = false; render(); return; }
    if (act === "bag-save") { saveBag(); return; }
    if (act === "bag-del") {
      if (!P.bagArmedDel) {
        P.bagArmedDel = true;
        render();
        setTimeout(function () {
          if (P.bagArmedDel) { P.bagArmedDel = false; if (S().page === "lists") { render(); } }
        }, 3000);
      } else {
        removeBag();
      }
      return;
    }
    if (act === "toggle") {
      P.editingId = null;
      ZX.editSection("lists", function (plan) {
        var it = ((plan.lists && plan.lists[kind]) || []).filter(function (x) { return x.id === id; })[0];
        if (it) { it.done = !it.done; }
      });
      return;
    }
    if (act === "edit") {
      P.editingId = id;
      render();
      return;
    }
    if (act === "cancel-edit") { P.editingId = null; render(); return; }
    if (act === "save-edit") { saveEdit(id); return; }
    if (act === "del") {
      P.editingId = null;
      ZX.editSection("lists", function (plan) {
        if (plan.lists && plan.lists[kind]) {
          plan.lists[kind] = plan.lists[kind].filter(function (x) { return x.id !== id; });
        }
      });
      ZX.toast("已删除这一项");
      return;
    }
    if (act === "clear-done") {
      var done = listsOf(kind).filter(function (x) { return x.done; });
      if (!done.length) { ZX.toast("当前没有已完成的条目"); return; }
      if (P.armedClear) {
        P.armedClear = false;
        var n = done.length;
        ZX.editSection("lists", function (plan) {
          if (plan.lists && plan.lists[kind]) {
            plan.lists[kind] = plan.lists[kind].filter(function (x) { return !x.done; });
          }
        });
        ZX.toast("已清空 " + n + " 项已完成的条目");
      } else {
        P.armedClear = true;
        render();
        setTimeout(function () {
          if (P.armedClear) { P.armedClear = false; if (S().page === "lists") { render(); } }
        }, 3000);
      }
    }
  }

  P.bind = function () {
    var root = document.getElementById("tab-lists");
    if (!root || root._zxBound) { return; }
    root._zxBound = true;
    root.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-act]");
      if (btn) { onAct(btn.dataset.act, btn); }
    });
    root.addEventListener("submit", function (e) {
      if (e.target && e.target.id === "lists-add-form") {
        e.preventDefault();
        addItem();
      }
    });
    root.addEventListener("change", function (e) {
      var tgt = e.target;
      if (tgt && tgt.id === "lists-scene") {
        P.scene = tgt.value || "";
        return;
      }
      if (tgt && tgt.id === "lists-hide-done") {
        P.hideDone = !!tgt.checked;
        try { localStorage.setItem("zx-hide-done", P.hideDone ? "1" : "0"); } catch (err) { /* 忽略 */ }
        render();
        return;
      }
      var sel = e.target.closest("select[data-assign]");
      if (!sel) { return; }
      var id = sel.getAttribute("data-assign");
      var val = sel.value;
      var kind = P.tab;
      ZX.editSection("lists", function (plan) {
        var it = ((plan.lists && plan.lists[kind]) || []).filter(function (x) { return x.id === id; })[0];
        if (it) { it.assignee = val; }
      });
    });
    root.addEventListener("keydown", function (e) {
      var t = e.target;
      if (!t) { return; }
      if (t.id === "lists-add-text") {
        if (e.key === "Enter") { e.preventDefault(); addItem(); }
        return;
      }
      if (t.id === "tpl-name") {
        if (e.key === "Enter") { e.preventDefault(); saveTemplate(); }
        else if (e.key === "Escape") { P.tplSaving = false; render(); }
        return;
      }
      if (t.id === "bag-name" || t.id === "bag-limit") {
        if (e.key === "Enter") { e.preventDefault(); saveBag(); }
        else if (e.key === "Escape") { P.bagForm = null; P.bagArmedDel = false; render(); }
        return;
      }
      if (t.closest && t.closest(".li-row.editing")) {
        if (e.key === "Enter" && t.tagName !== "SELECT") {
          e.preventDefault();
          var row = t.closest(".li-row");
          saveEdit(row.dataset.id);
        } else if (e.key === "Escape") {
          P.editingId = null;
          render();
        }
      }
    });
  };

  P.render = render;

  window.ZXPages = window.ZXPages || {};
  window.ZXPages.lists = P;
})();
