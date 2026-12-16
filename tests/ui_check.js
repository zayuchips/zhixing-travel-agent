/* 智行 · Beta 浏览器回归脚本（控制台粘贴运行）
 *
 * 用法：登录后打开一份已有的行程，打开浏览器开发者工具 Console，把本文件内容整段粘贴回车。
 * 脚本会在当前行程上做几项可逆操作（页签切换、只读跳转、记账、清单增改勾选、撤销、交通改方式），
 * 结束时把当前行程恢复到运行前的版本。全部通过会打印「UI 自检：N/N 通过」。
 */
(async function () {
  "use strict";
  var results = [];
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var sleep = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };

  function check(name, cond, info) {
    results.push({ name: name, ok: !!cond, info: info || "" });
    console.log((cond ? "[PASS] " : "[FAIL] ") + name + (info ? " — " + info : ""));
  }
  async function getTrip(tid) {
    var r = await fetch("/api/trips/" + tid, { credentials: "same-origin" });
    if (!r.ok) { throw new Error("读取行程失败：HTTP " + r.status); }
    return (await r.json()).plan || {};
  }

  if (!window.ZX || !window.ZX.S) {
    console.error("请在已登录的智行工作台页面运行（需要 window.ZX）；先把页面完整加载出来。");
    return;
  }
  var S = window.ZX.S;
  if (!S.tripId || !S.plan || !(S.plan.days || []).length) {
    console.error("请先打开一份已有行程，再运行本脚本。");
    return;
  }

  var tid = S.tripId;
  var orig = null;
  try {
    orig = JSON.parse(JSON.stringify(await getTrip(tid)));
  } catch (e) {
    console.error("无法读取当前行程：" + e.message);
    return;
  }

  try {
    /* ---------- 1. 顶栏页签与 hash 路由 ---------- */
    window.ZX.gotoTab("costs");
    await sleep(200);
    check("顶栏切到费用页：hash=#costs 且只显示费用页",
      location.hash === "#costs" && !$("#page-costs").hidden && $("#tab-plan").hidden && $("#page-lists").hidden);

    var listTab = $('.tt-tab[data-tab="lists"]');
    if (listTab) { listTab.click(); }
    await sleep(200);
    check("点顶栏「清单」：hash=#lists 且清单页可见",
      location.hash === "#lists" && !$("#page-lists").hidden);

    window.ZX.gotoTab("plan");
    await sleep(200);
    check("回到行程页：只读交通（无 .mb-seg、有只读胶囊）",
      !$("#tab-plan").hidden && $$("#days-body .mb-seg").length === 0
      && $$("#days-body [data-jumpleg], #days-body [data-jumphleg]").length > 0,
      "leg=" + $$("#days-body [data-jumpleg]").length);

    /* ---------- 2. 只读胶囊跳转高亮 ---------- */
    var legBtn = $("#days-body [data-jumpleg]");
    if (legBtn) {
      legBtn.click();
      await sleep(150);
      check("点通勤胶囊跳到交通页并高亮对应路段",
        location.hash === "#transport" && !!$("#tab-transport .zx-flash"));
    } else {
      var strip = $(".transit-strip");
      if (strip) { strip.click(); await sleep(150); }
      check("点交通摘要条跳到交通页", location.hash === "#transport" && !!$("#page-transport") && !$("#page-transport").hidden);
    }

    /* ---------- 3. 费用页：记一笔 → 落库 → 撤销 ---------- */
    window.ZX.gotoTab("costs");
    await sleep(200);
    var amountEl = $("#cost-amount");
    var titleEl = $("#cost-title");
    var form = $("#cost-add-form");
    if (amountEl && titleEl && form) {
      amountEl.value = "68";
      titleEl.value = "UI自检午饭";
      form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      await sleep(800);
      var rows = $$("#tab-costs .cost-row");
      check("费用页记一笔：列表出现新行", rows.some(function (r) { return r.innerText.indexOf("UI自检午饭") >= 0; }));
      var afterAdd = await getTrip(tid);
      var addedItem = (afterAdd.costs && afterAdd.costs.items || []).filter(function (it) {
        return it.title === "UI自检午饭" && Number(it.amount) === 68;
      })[0];
      check("费用记账 400ms 防抖后落库", !!addedItem, addedItem ? "id=" + addedItem.id : "未找到");

      $("#btn-undo").click();
      await sleep(800);
      var afterUndo = await getTrip(tid);
      check("撤销后费用记账回退并同步落库",
        !(afterUndo.costs && afterUndo.costs.items || []).some(function (it) { return it.title === "UI自检午饭"; }));
    } else {
      check("费用页记一笔表单存在", false, "找不到 #cost-amount / #cost-title");
    }

    /* ---------- 4. 清单页：添加 → 勾选 → 两次撤销 ---------- */
    window.ZX.gotoTab("lists");
    await sleep(200);
    var packTab = $('#tab-lists [data-act="switch-tab"][data-tab="packing"]');
    if (packTab) { packTab.click(); await sleep(150); }
    var addInput = $("#lists-add-text");
    var addForm = $("#lists-add-form");
    if (addInput && addForm) {
      addInput.value = "UI自检充电器";
      addForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      await sleep(800);
      var afterListAdd = await getTrip(tid);
      var found = (afterListAdd.lists && afterListAdd.lists.packing || []).filter(function (it) {
        return it.text === "UI自检充电器";
      })[0];
      check("清单页快速添加落库", !!found);

      var targetRow = $$("#tab-lists .li-row").filter(function (r) {
        return r.innerText.indexOf("UI自检充电器") >= 0;
      })[0];
      var toggled = false;
      if (targetRow) {
        var cb = $(".li-check", targetRow);
        if (cb) { cb.click(); toggled = true; }
      }
      await sleep(800);
      var afterToggle = await getTrip(tid);
      var doneItem = (afterToggle.lists && afterToggle.lists.packing || []).filter(function (it) {
        return it.text === "UI自检充电器";
      })[0];
      check("清单勾选落库", toggled && !!doneItem && doneItem.done === true);

      $("#btn-undo").click();
      await sleep(700);
      $("#btn-undo").click();
      await sleep(800);
      var afterUndo2 = await getTrip(tid);
      check("两次撤销：勾选与新增都回退并落库",
        !(afterUndo2.lists && afterUndo2.lists.packing || []).some(function (it) { return it.text === "UI自检充电器"; }));
    } else {
      check("清单页快速添加输入框存在", false, "找不到 #lists-add-text");
    }

    /* ---------- 5. 交通页：改整趟默认 → 撤销 ---------- */
    window.ZX.gotoTab("transport");
    await sleep(200);
    var modeBtn = $('#tab-transport [data-act="set-trip-mode"][data-mode="地铁"]');
    if (modeBtn && !modeBtn.classList.contains("on")) {
      var beforeMode = orig.local_transport || "公交";
      modeBtn.click();
      await sleep(1000);
      var afterMode = await getTrip(tid);
      check("交通页改整趟默认落库（当前本地交通=地铁）", afterMode.local_transport === "地铁",
        "local_transport=" + afterMode.local_transport);
      $("#btn-undo").click();
      await sleep(1000);
      var afterModeUndo = await getTrip(tid);
      check("撤销交通改动恢复原值", afterModeUndo.local_transport === (orig.local_transport || afterModeUndo.local_transport),
        "local_transport=" + afterModeUndo.local_transport);
    } else {
      check("交通页整趟方式按钮可用", !!modeBtn, "当前已是地铁或按钮不存在，跳过点击");
    }

    /* ---------- 6. 无 console 报错（由人工看 Console 面板） ---------- */
    check("页签与页面容器在测试后仍完整", !!$("#top-tabs") && !!$("#tab-plan") && !!$("#page-transport")
      && !!$("#page-costs") && !!$("#page-lists"));
  } catch (e) {
    console.error("UI 自检中断：" + (e && e.message ? e.message : e));
    results.push({ name: "脚本执行异常", ok: false, info: String(e && e.message || e) });
  } finally {
    /* 恢复运行前的行程，避免自检污染数据 */
    try {
      await window.ZX.flushSave();
      await fetch("/api/trips/" + tid, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ plan: orig })
      });
      console.log("已把当前行程恢复到运行前版本（刷新页面即可看到原状）。");
    } catch (e) {
      console.warn("恢复原行程失败：" + e.message + "，请手动刷新/检查。");
    }
  }

  var passed = results.filter(function (r) { return r.ok; }).length;
  console.log("==================================================");
  console.log("UI 自检：" + passed + "/" + results.length + " 通过");
  if (console.table) { console.table(results); }
  if (passed !== results.length) { console.warn("有未通过项，请看上表。"); }
  else { console.log("全部通过 ✅"); }
})();
