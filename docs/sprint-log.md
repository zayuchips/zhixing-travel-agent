# BMPT · Beta 冲刺日志

> 规范：每天一行，写「做了什么 / 卡在哪 / 怎么解决」；站会决策另起一行。
> 本文件由团队维护，2026-12-16 之后的每日记录由各负责人按实际进展补充（下方已留模板，不代填）。

## 2026-12-16（周三）Beta 启动 · 契约冻结与全量落地

- **段翔晖（后端 / 工具层）**：新增 `mcp/tools/costs.py`（归一化 / 实际与预计汇总含城际 / 增改删 / 预算 / `booking_id` 关联 / B12 多币种冻结汇率）、`lists.py`（归一化去重 / `suggest` 规则生成 / `merge` 保留勾选态 / 模板快照与套用 / 箱包与 `weight_summary`）、`transport.py`（市内三层 `set_mode` / `save_booking` / `delete_booking`）、`sortday.py`（最近邻 + 2-opt、锁定槽位、0.2km 阈值）、`fx.py`（Frankfurter 取率 / 12h 缓存 / 可读错误）；`recalc.py` 增加 `intercity_cost / grand_total` 并调用两套 normalize，`health.py` 的 `OVER_BUDGET` 改按 `grand_total`；`server.py` 新增 3 条基础接口 + `sort-day`、模板 4 条、`/api/fx`，`_apply_trip` 支持 `transport/costs/lists` 卡片且不二次重算，`_trip_digest` 补交通/费用/清单摘要；`db.py` 新增 `list_templates` 表与 4 个带 `user_id` 的函数；`config.py` 增加 FX 配置；`pi_bridge / local_agent` 映射新卡片；`SYSTEM.md` 写入跨页规则、外币、模板、顺路排序与确认短信直填。卡点：`lists.normalize` 早期只处理 `packing/todo`，加 `bags` 后空结构断言要同步改；另外 `deleteBooking` 前端只删 `bookings` 不清 `travel` 镜像会被 `bookings.ensure` 从旧镜像重建，改为同步清 `travel[kind]`。
- **王尉人（前端 / 全栈）**：顶栏四页签 + hash 路由 + 移动端两行顶栏；`window.ZX` 桥与 `ZXPages` 模块化；`editSection`（400ms 防抖 + 跨页撤销按差异选接口 + 整份 PATCH 回包保留未保存 section）；行程页交通只读化与 `.zx-flash` 跳转定位；新增 `page-transport.js`（城际卡增改删 / B7 记支出 / 三层继承 + 酒店段 / B9 导入入口）、`page-costs.js`（四卡 / 对照表 / 按天列表 / 行内编辑 / B8 CSV / B12 币种与汇率行）、`pages.css`；天菜单顺路排序、行菜单锁定与锁图标；B8 清单模板菜单、箱包概览与编辑、打印样式、隐藏已备、场景下拉、Markdown/CSV 导出。
- **谢毕护（测试 / 部署）**：新增 `tests/test_costs.py`（29 例）、`test_lists.py`（33 例）、`test_transport.py`（21 例）、`test_sort.py`（12 例）、`test_fx.py`（8 例），共 103 用例全离线；`tests/acceptance.py` 保留原 102 项并追加 AC-100~AC-119（基础 35 + B10 5 + B11 9 + B12 8），工具数断言 11→15，AC-96 飞猪入离日期改为未来日期避免过期跳过；新增 `tests/ui_check.js`（13 项，控制台粘贴或注入运行，自动恢复当前行程）。
- **封超（产品 / 文档）**：清单页交互与样式（两 tab / 分组 / 负责人 / 快速添加 / 生成 / 清空已完成 / B8 导出与隐藏已备 / B11 模板与箱包）；README §4.14、API 表、工具表、目录结构、局限与版本记录；`docs/需求规格说明书.md` 升级 V1.4 追加第 10 章 Beta 增量；博客初稿与发布会脚本（`beta冲刺/`）。
- **站会决策**：
  1. 扩展池按 B10 → B12 → B11 → B9 → B8 顺序全部落地，不做「半接线」；未做的真实项写进 README 局限与博客 backlog（会诊实录迁移、公交地铁真实班次、协作/分账、CI 等）。
  2. 顺路排序只按球面直线距离，不调 OSRM 矩阵；时刻与通勤一律交回 `recalc.recompute`，界面不宣称实时路况。
  3. 费用/清单接口不触发 `recalc.recompute`，以 AC-113 断言时刻与总价不变。
  4. 数据契约沿用计划 §4.1：`total_cost` 保持四拆合计，新增 `grand_total` 给预算与体检统一口径；`costs/lists` 读写两端归一化，旧行程读接口补规范空结构。
  5. 验收口径：单元测试 103 全过；`python tests/acceptance.py` 159 通过 / 0 失败 / 0 跳过；`ui_check.js` 13/13 通过。
  6. 遗留：截图与录屏由王尉人按 `beta冲刺/screenshots/` 清单补拍；成员体会必须本人写，不用统一模板。

---

## 2026-12-17（周四）
- 待补（各成员按当日实际工作填写）

## 2026-12-18（周五）
- 待补

## 2026-12-19（周六）
- 待补

## 2026-12-20（周日）
- 待补

## 2026-12-21（周一）
- 待补
