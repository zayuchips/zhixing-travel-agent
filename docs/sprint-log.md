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

- **王尉人（前端 / 全栈）**：交通 / 费用 / 清单三页布局重构——交通（城际卡 + 市内三层路段表）、费用（四张 KPI 卡 + 明细/记一笔双栏 + 分类对照）、清单（看板 + 箱包侧栏）；补可读性色板（`--muted` 等）与触屏点击区；精简页面文案，移除「从短信导入」入口与清单「清空已完成」。卡点：1280 宽下三列挤压，改成「主区 + 侧栏」，≤920px 折单列。
- **封超（产品 / 文档）**：README §4.14、SRS 第 10 章、Beta 计划副本与 sprint-log 同步新口径；统一「记录 ≠ 已支付」「路线 / 估」标注。
- **谢毕护（测试 / 部署）**：全量单测 103 通过；验收 159 通过 / 0 失败 / 0 跳过；`ui_check.js` 13/13。
- **段翔晖（后端 / 工具层）**：复核 `_apply_trip` 对 `transport / costs / lists` 三张卡片的落库与「不二次重算」约定，核对 `costs / lists` 读写归一化。
- **站会决策**：按用户反馈移除短信导入与清单页清空已完成；页面只留必要说明文字。

## 2026-12-18（周五）

- **王尉人（前端 / 全栈）**：登录页改分栏布局（点阵世界 canvas + 表单 + 演示按钮），新增 `static/world.js`，登录后播起飞过场动画；口号改为 `Your Trips , Your Plan.`，顶栏页签居中修正；隐藏输入框聚焦方框；交通页市内路段改为按真实地点（哪家酒店 → 哪家餐厅）规划并补路段起终点坐标；移除清单页「智能生成初稿」按钮；清单「模板 / 导出」先做成底部悬浮栏。
- **段翔晖（后端 / 工具层）**：新增 `mcp/tools/amap_legs.py`（高德公交 / 步行 / 驾车明细解析、坐标 + 方式缓存 7 天、限速 0.2s 与 `10021` 重试、`enrich_batch`）；`recalc` 输出路段起终点坐标；`transport.edit` 的 `scope=leg` 支持餐厅名；`server.py` 新增 `POST /api/trips/<id>/legs/enrich`；新增 `tests/test_amap_legs.py` 7 例。
- **谢毕护（测试 / 部署）**：跑单测 113 通过；验收 158 通过 / 0 失败 / 1 跳过（AC-11 雨天条件本次预报窗口未触发）；`ui_check.js` 13/13；确认高德失败时页面上估算仍正常显示。
- **封超（产品 / 文档）**：README 增补高德明细、登录页与局限条目；`.env.example` 补 `AMAP_LEG_TTL`。

## 2026-12-19（周六）

- **段翔晖（后端 / 工具层）**：定位并修复「退出登录 501」——HTTP/1.1 keep-alive 下 `POST /api/logout` 的 `{}` 请求体未被读取，残留字节粘到下一请求行被当成方法名；改为 `_handle` 统一读 `_raw_body`、`finally` 排空，并用同一连接 `logout → /api/session` 验证。
- **王尉人（前端 / 全栈）**：清单页「模板 / 导出」从右下悬浮栏移回页头右侧下拉（窄屏整行）；重拍清单 / 移动端 / 模板 / 跨页记账截图（真实模型在费用页说「记一笔，午饭 68 元」→ 状态栏提示已记一笔 → 撤销恢复原 3 笔）。
- **谢毕护（测试 / 部署）**：复跑单测 113 / 验收 158 通过 + 1 跳过 / `ui_check.js` 13/13，确认退出登录修复无回归。
- **封超（产品 / 文档）**：整理 Beta 博客终稿与发布会脚本到最终界面；未来方向定为多人协作、社区分享、社交平台攻略导入。
- **站会决策**：验收口径如实写「158 通过 / 0 失败 / 1 跳过（天气条件未触发）」；短信导入不写进特色功能，记入「已移除」与已知局限。

## 2026-12-20（周日）

- **王尉人（前端 / 全栈）**：新增 `desktop.py`（起服务 + 选端口 + 自动开浏览器 + 首次导入 demo 示例行程）与 `scripts/build_exe.bat`，用 PyInstaller 打出免安装 onedir 版 `dist/Zhixing/Zhixing.exe`（约 30 MB，压缩包 12 MB）；`config.py` 区分只读资源 `RES_DIR` 与可写 `ROOT_DIR/DATA_DIR`（数据库 / `.env` / 上传 / 缓存 / 攻略写 exe 同目录 `data/`），`cities.json` 走随包回退，静态资源与 `SYSTEM.md` 走随包路径；攻略产物改写到 `data/guides`（URL 仍 `/static/guides/...`，兼容旧的路径穿越防护）；新增 `data/demo_seed.json`。
- **验证（打包版）**：双击逻辑实测——`PORT=8123 Zhixing.exe --new` 约 3–4 秒就绪；`/`、`/static/pages.css` 200；登录 `demo / demo1234` 后 `/api/trips` 返回两份示例行程；`/static/guides/x.html` 200 且 `/static/../config.py` 404；设置接口成功写 exe 目录 `.env`。清掉测试数据后交付。
- **封超（产品 / 文档）**：README 增补 §3.3.1「打包成 Windows exe」——构建命令、数据位置、首次示例数据、哪些需 Key / 联网、飞猪实时房价需目标机自装 `flyai` CLI（缺失时可手填，不内置 Node）、SmartScreen / onedir 分发注意。
- **站会决策**：初版飞猪实时房价不内置 Node / flyai、也不改走非官方 HTTP；随后按用户要求改为内置（见下条追加）。
- **王尉人（前端 / 全栈）**：README 按 v3.1.0 重写（514 行，替换原先 1375 行的多版本拼接内容）：统一为当前实际功能与口径（四页工作台 / 跨页智能体 / 15 工具 / 设置页按账号 Key / exe 与在线预览 / 分发渠道 / 测试 113+158+1 skip / 13/13 / 已知局限），新增 `docs/screenshots/v3/` 当前版截图 8 张，删除过时的 PNG/PDF 导出、旧单页、Pi 必装等描述。
- **同日追加（改为内置 Node / flyai）**：新增 `scripts/prepare_vendor.py` 从本机拷贝 `node.exe`（83 MB）与 `@fly-ai/flyai-cli` 的单文件 `flyai-bundle.cjs`（68 KB）到 `vendor/flyai/`；`fliggy.py` 的 `_cli()` 改为命令前缀列表、优先随包 node+bundle、再退系统 `flyai`，子进程加 `CREATE_NO_WINDOW`；`build_exe.bat` 增加 `--add-data "vendor;vendor"`。实测：仅系统 PATH、空 HOME、只传 `FLYAI_API_KEY` 启动 exe，`hotel.quote` 返回飞猪真实报价（¥136）；新包 113 MB（zip 43.6 MB），`vendor/` 不入库。

- **同日追加（在线预览数据与 Key 全链路）**：重做 `data/demo_seed.json`——成都 5 天（去程 G1 + 返程 3U8735、酒店确认号、22 笔记账含 USD 8.99 冻结汇率、24 项行李 / 10 项待办 / 3 个箱包、预算 5000、D5 打车覆盖）、泉州 2 天（G1609 / G1610、11 笔记账、15 项行李 / 6 项待办 / 2 个箱包、预算 1200），并补 3 个模板（周末短途 / 冬季 5 日行李 / 高铁出行待办）；城际与预订关联账目、多币种、顺路顺序、路段重算均已核对。
- **线上部署**：`zhixing-online/` 换新 DB（`DB_PATH=data/zhixing_demo_live.db`，避免旧沙箱 `-wal/-shm` 残留；此前复写同名库导致 `/api/trips` 500）；`mcp/tools/fliggy.py` 的 `_cli()` 支持「目录内 bundle + 系统 node」；`zhixing-online/vendor/flyai/flyai-bundle.cjs` 随部署携带，托管沙箱 Node 可直接跑 FlyAI。不填 Key 时默认设置保持干净。
- **线上实测（真实 Key，测完已重新发布干净库）**：`/api/trips/1/legs/enrich` 返回「地铁4号线 → 地铁5号线（换乘 1 次）· 63 分 · ¥5」；`hotel.quote` 约 2.4s 返回飞猪真实报价；对话「只回复四个字：模型可用」0.7s 正确回复，带天气工具调用；`demo` 登录后两行程 / 3 模板 / 空设置正常。最终访问链接不变。

## 2026-12-21（周一）
- 待补
