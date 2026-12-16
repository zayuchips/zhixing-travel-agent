# BMPT-Beta 冲刺计划

| 项 | 内容 |
|---|---|
| **课程** | 计科24级78班（广东工业大学 · 计算机学院） |
| **作业** | Beta 冲刺（博客 + 实践课发布会 Sale 软件） |
| **团队名称** | BMPT |
| **团队成员** | 3124004167-段翔晖、3124004180-王尉人、3124004186-谢毕护、3124004168-封超 |
| **冲刺周期** | 2026-12-07 – 2026-12-21（项目 12-15 才完成 Alpha 收口，**实际可用开发窗口为 12-16 – 12-21 共 6 天**，含周末） |
| **基线** | v2.9.0：102 项验收全绿 / 11 个 MCP 工具 / 纯 Python 标准库 + 原生 JS，零第三方依赖 |
| **目标版本** | **v3.0.0** |
| **参考源码** | 本机 TREK 仓库 `C:\Users\wang\Desktop\TREK`（已按实际源码核对，见 §1.4） |
| **版本** | 计划 v1.2（2026-12-16，增补 B10 顺路排序、B11 清单模板库/箱包重量、B12 多币种/汇率；均列入 P2 扩展池） |

> 一句话目标：**把单页工作台拆成类 Trek 的四页顶栏（行程 / 交通 / 费用 / 清单），大小交通独立成页、预算能对实际花费、行前有清单，并让智能体能通过对话操作这四页。**

---

## 0 一页结论

- **交付内容**：顶栏四页签（行程 / 交通 / 费用 / 清单）＋ 交通页作为大小交通唯一编辑入口 ＋ 费用页「预算估算 + 实际记账」＋ 清单页「行李清单 + 行前待办 + 按天气/行程生成」＋ 智能体新增 3 个工具，可跨页改交通、记账、改清单；另参考 TREK 源码加增补：B7 预订↔花费联动、B8 清单导出/隐藏已备/费用 CSV、B9 确认短信直填；**B10 顺路排序（最近邻 + 2-opt）、B11 清单模板库 + 箱包重量、B12 实际花费多币种/冻结汇率**列入 P2 扩展池（详见 §2.1、§2.3）。
- **杀手级功能（发布会主打）**：**一份行程、四页联动，动口就能改。** 智能体不只排行程，还能改交通方式/城际段、记一笔花费、按天气生成清单；每处改动当场落库、可撤销、说得清依据。TREK 是给人手点的工具，智行是**能听懂话、替你改、并解释改了什么**的工作台。
- **验收口径**：既有 102 项验收全部保持通过。**基础承诺（B1–B7）**：新增约 35 个断言检查（AC-100 ~ AC-114，总数 ≥ 137），3 组离线单元测试（unittest，≥ 31 个用例），工具 11 → 14。**扩展池（B8–B12）**：每落地一项追加对应断言与单测（B10 落地工具 14 → 15）；全落地时验收约 ≥ 159、单测 ≥ 46 个用例；最终以实际落地项统计，未落地项在博客如实写 backlog。零第三方依赖，不建除 `list_templates` 外的新表、不做 DB 迁移。
- **时间现实**：只剩 5 个完整工作日（12-17 – 12-21），按 4 人 × 3h/天 ≈ 20 人天容量；P0 + B7 已约 19.7 人天，**扩展池 B8–B12 约 4.6 人天（全量约 24.3 人天）装不进承诺范围**，只作为「提前完成才做、按序落地、12-19 18:00 统一评审、12-20 12:00 硬冻结」的扩展池，不占核心验收。砍单顺序见 §2.3。

---

## 1 背景与目标

### 1.1 Beta 作业要求拆解

| 作业要求 | 对应交付物 | 本计划落点 |
|---|---|---|
| 博客 1：列出 Alpha 后仍存在的问题，给出探索思路和解决过程 | 博客第 2 节 + `docs/sprint-log.md` 过程记录 | §1.2、§10 记录模板；用真实「现象 → 探索 → 解法 → 证据」写，不事后编 |
| 博客 2：介绍特色功能，并截图或视频展示 | 四页截图 + 对话跨页操作截图 + 30–60 秒录屏（兜底） | §9.2 截图清单，存 `beta冲刺/screenshots/` |
| 博客 3：关键模块自动化单元测试，并截图展示 | `tests/test_costs.py`、`test_lists.py`、`test_transport.py` + 运行截图 | §5.1 用例清单，一条命令可复现 |
| 博客 4：团队协作记录 + 每人 Beta 体会和收获（≥100 字） | `docs/sprint-log.md` + 四人各写各的（≥100 字） | §10；体会必须本人写，禁止统一模板 |
| 博客 5：GitHub 仓库链接，更新文档与代码到团队仓库 | README / SYSTEM.md / 需求规格 / 冲刺计划与日志全部入库；打 tag `v3.0.0` | §9.4；仓库 https://github.com/zayuchips/zhixing-travel-agent |
| 发布会 1：总体使用流程、杀手级功能、未来方向、自由发挥 | 6–7 分钟发布脚本 + 现场 demo | §9.3；主线「四页 + 一句话跨页联动」 |
| 发布会 2：现场随机抽两位同学体验 | 两张任务卡（A/B）+ 预置账号与行程 + 失败降级预案 | §9.3 体验脚本；无 Key 也能完成 |
| 发布会 3：答疑 | Q&A 预案表（口径、数据、测试、分工、与 Trek 区别） | §9.3 |

### 1.2 Alpha 遗留问题与 Beta 处理口径

| # | Alpha 遗留问题（来自冲刺总结） | Beta 是否处理 | 处理方式 / 说明 |
|---|---|---|---|
| 1 | 专家会诊实录只到接口，展示卡没搬进新工作台 | **本轮不做** | 探索思路：在行程页来源区挂折叠入口，复用会话消息里的专家卡；因四页迁移占用全部前端时间，如实留在 backlog，不写进「已完成」 |
| 2 | 公交 / 地铁仍按平均速度估算，步行没有真实路网 | **不改数据源** | 无公开免 Key 班次与步行路网；本轮把「估 / 真实路线」的口径统一收进交通页脚注与每段胶囊，标注更醒目 |
| 3 | 重排挤不下会移出点位（有提示、可撤销，仍是破坏性操作） | **本轮不做** | 方案是「先给建议再执行」，改动重算核心，Beta 窗口不够，留 backlog |
| 4 | 外部依赖多，降级路径断言不全 | **部分处理** | 新增能力全部离线可测（unittest 不联网、不依赖 Key）；费用/清单接口不调用任何外部服务 |
| 5 | 前端回归靠人工脚本，没进 CI | **部分处理** | 关键逻辑与契约进 unittest + acceptance；浏览器脚本固化为 `tests/ui_check.js`（本地运行，不引入 Node 依赖到产品），CI 接入放 backlog |
| 6 | 单机 SQLite，无并发压测 | **本轮不做** | 优先级低于产品功能；如实列为局限 |
| 7 | 多步编排慢（完整攻略 60–110 秒） | **本轮不改** | 新工具都是单步、不增加轮次；模型提速不在本轮范围 |
| 8 | **新发现**：信息都堆在一页，大小交通的入口藏在行内、悬浮菜单、弹层第三页 | **本轮解决（B1 + B2）** | 顶栏四页 + 交通页唯一编辑入口 |
| 9 | **新发现**：预算只有「猜的」，没有「实际花的」 | **本轮解决（B3）** | 费用页：预计四拆 + 城际票价 + 实际记账 + 对照 |
| 10 | **新发现**：行程排完就结束，出发前带什么、还要订什么没人管 | **本轮解决（B4）** | 清单页：行李清单 + 行前待办 + 规则生成 |
| 11 | **新发现**：城际大交通票价没进预算与体检口径 | **本轮解决（B3）** | 新增 `summary.grand_total`，费用页与超预算体检统一口径；`total_cost` 保持四拆不动以兼容旧断言 |
| 12 | **新发现**：单页无 URL 状态，刷新/分享无法回到同一视图 | **本轮解决（B1）** | hash 路由 `#plan / #transport / #costs / #lists`，刷新保留页签 |
| 13 | **新发现**：一天的点位顺序全靠手拖，绕路没有「一键顺路」；TREK 有 nearest-neighbor + 2-opt 排序 | **扩展池（B10）** | 新增 `order_locked` 锁定与「顺路排序」；按直线距离优化（不新增路网请求），排完由既有 `recalc` 按真实路网重算时刻与通勤；直线总距离减少 ≥0.2 km 才改，否则提示「已顺路」 |
| 14 | **新发现**：清单生成一次性的，不能把一份好清单存下来下次复用；没有箱包与重量管理 | **扩展池（B11）** | 用户级 `list_templates` 表（另存/套用/删除，模板不含打勾态）；`plan.lists.bags` + 条目 `bag_id/weight_g`，按 `weight_g × qty` 汇总与超限提示 |
| 15 | **新发现**：费用只能记人民币；旅途中外币消费（美元/港币/日元）没法原样记、没有汇率口径 | **扩展池（B12）** | 实际花费支持 11 种常用币种，入账时冻结 `rate`（1 外币 = X CNY），汇总仍折成人民币；预计与预算保持人民币不变；汇率取 Frankfurter，取不到就手填并标来源，不静默猜 |

### 1.3 Beta 要回答的三个真问题 + 一个能力缺口

| 问题 | 具体表现 | Beta 的回答 |
|---|---|---|
| **入口散** | 改交通要去天头药丸、行内胶囊、悬浮菜单、弹层第三页找；用户不知道哪一层在生效 | 交通页独立：城际一段一段列出来；市内三层（整趟 / 当天 / 单段）写在同一张表里，每行标清「跟随谁 / 自己设的」 |
| **算得到 ≠ 花得清** | 只有「预计 ¥xxx」，旅途中花掉的钱没处记，和预算对不上 | 费用页：预算 + 预计四拆（含城际）+ 已记录实际；分类对照、按天小计、预算进度与超支提示；预订票价可一键记为实际支出并互相关联 |
| **排完就结束** | 出发前「带什么、还有啥没订」没有承接 | 清单页：行李清单 + 行前待办；按天数、天气、行程标签生成初稿，可勾选、指派、删改，可打印/导出带走 |
| **智能体只碰行程** | 对话只能排/改行程，其他页面纯手动 | 3 个新 MCP 工具（`transport.edit` / `costs.edit` / `lists.edit`），对话能跨页操作，同一套 `edit_token` 权限；粘贴 12306/机票确认短信可直接抽成城际段 |

### 1.4 参考的 TREK 源码（`C:\Users\wang\Desktop\TREK`，已核对）

| TREK 位置 | 实际是什么 | 本项目的取舍 |
|---|---|---|
| `client/src/pages/TripPlannerPage.tsx` | 顶栏/行程页签：`plan`、`tours`、`transports`、`buchungen`、`listen`、`finanzplan`、`dateien`…，按 addon 开关显示 | 只取四页：行程 / 交通 / 费用 / 清单；不加 Tours、Files、Collab、Journal |
| 同上 `activeTab === 'transports'` | **Transports = 交通类预订列表**（`ReservationsPanel` 过滤 `TRANSPORT_TYPES`：航班、火车等），另有 `buchungen` 放非交通预订 | 我们的「交通页」= TREK 的 Transports + 市内通勤三层继承；住宿留在行程页；预订不再单列页签 |
| `client/src/pages/tripPlanner/ListsContainer.tsx` | Lists = 行李清单 + 待办两个子 tab，带计数；工具菜单有排序、隐藏已备、清空已勾、导入、存模板、箱包 | 取：两类清单、分类、勾选、负责人、进度、生成、清空已完成；增补参考：导出（打印/Markdown/CSV）、隐藏已备（B8） |
| `client/src/components/Packing/PackingExportMenu.tsx` | 清单导出：打印、Markdown、CSV | 直接借到 B8（纯前端导出 + 打印样式） |
| `client/src/components/Budget/costsModel.ts`、`CostsPanel.tsx` | 费用：分类/按天汇总、筛选、CSV（`buildCostsCsv`）、多币种与冻结汇率（`exchange_rate`，Frankfurter）、多人分摊与结算、收据扫描 | 取：分类对照、按天、预算、CSV 导出；**B12 借「每笔费用带币种 + 入账冻结汇率 + 展示原币与折算」**（汇率来自 Frankfurter，不做分账/结算、不做预算换算/收据 OCR） |
| `client/src/components/Planner/BookingCostsSection.tsx`、`useBookingExpenseEditor.ts` | 预订弹窗里可直接创建/关联/解绑费用，一条预订可挂多笔 | 借到 B7：一条预订先支持挂 1 笔，复制金额后各自独立；解绑保留账目 |
| `client/src/components/Map/RouteCalculator.ts`（`optimizeRoute`） | 一天的路线优化：**最近邻初始化 → 2-opt 消除交叉**，可用住处作为起/终点锚点（`start`/`end anchors`），往返时把起点朝向最近酒店 | 借到 B10：同样的 nearest-neighbor + 2-opt；差异是只用直线距离（不调路网矩阵，避开限流）、固定餐次/备注的槽位、支持 `order_locked`；排完由既有 `recalc` 走 OSRM 算真实通勤 |
| `shared/src/packing/packing.schema.ts`、`server/src/services/packingService.ts` | 清单条目有 `quantity / weight_grams / bag_id`；箱包 `name / color / weight_limit_grams`，服务端汇总 `total_weight_grams`；另有模板、assignees、三级可见性 | 借到 B11：**条目重量（单件 g）× 数量**、箱包限重与超限提示、用户级模板（另存/套用/删除）；不取箱包成员、可见性分级、管理员模板 |
| `README.md`「Booking import」「AI assistant」 | 确认邮件/PDF 经 KItinerary 或 AI 解析成预订草稿，人工复核后保存；AI 改动先出建议卡再应用 | 轻量借到 B9：对话里粘贴确认短信/文本，模型先复述字段再确认落库；不做 EML/PDF/PKPass 专用解析与建议卡框架 |

> 说明：TREK 的多用户 WebSocket、权限矩阵、插件、离线 PWA、Tours、多人分账/结算等均不在本轮范围；我们的实现仍保持 Python 标准库 + 原生 JS，不照搬其技术栈。B10–B12 是对 TREK 三个具体机制的**简化借鉴**，范围与口径见 §3.6；它们属于扩展池，不进入基础承诺。

---

## 2 范围与优先级

### 2.1 需求总表（B1–B7 为承诺范围；B8–B12 为 P2 扩展池）

| 编号 | 需求 | 优先级 | 关键产出 | 验收 |
|---|---|---|---|---|
| **B1** | 顶栏与四页壳 | P0 | 顶栏四页签；hash 路由；三张新页面容器；空行程态；移动端两行顶栏；底部对话胶囊全页常驻，占位文案随页变化 | AC-100、浏览器检查 |
| **B2** | 交通页 + 行程页只读化 | P0 | 城际 booking 列表/新增/编辑/删除/改状态；市内三层继承编辑；酒店往返段；行程页只读胶囊点击跳转定位 | AC-97/98（既有）、AC-113、浏览器检查 |
| **B3** | 费用页 | P0 | 预算可改；预计四拆 + 城际票价；实际记账增改删；分类对照、按天分组、剩余/超支；口径脚注；导出 CSV | AC-101 ~ AC-105、AC-111、AC-112、浏览器检查 |
| **B4** | 清单页 | P0 | 行李清单 + 行前待办；分类、勾选、负责人、数量、删改；总进度与分类进度；一键生成初稿；清空已完成；导出（打印 / Markdown / CSV）、隐藏已备、场景标签生成 | AC-106 ~ AC-109、浏览器检查 |
| **B5** | 智能体跨页操作 | P0 | 3 个新工具 + 卡片落库链路 + digest/SYSTEM 更新 + 工具摘要；有 Key 走模型，无 Key 页面功能完整（B10 落地再加第 4 个工具） | AC-105、AC-110、单元测试 |
| **B6** | 测试、文档与发布 | P0 | 基础三套 unittest + acceptance 102 → ≥137；扩展项落地同步追加；README / SYSTEM / 需求规格更新；博客、截图、录屏、发布脚本；tag `v3.0.0` | §5、§9 清单 |
| **B7** | 预订 ↔ 费用联动（TREK `BookingCostsSection`） | P1 | 城际卡「记为实际支出 / 已记支出」；费用条目带 `booking_id`、`来自预订` 标、点回交通页；删预订只解绑不删账；同一预订不重复建 | AC-114、浏览器检查 |
| **B8** | 清单导出、隐藏已备与费用 CSV（TREK `PackingExportMenu` / `buildCostsCsv`） | P2 扩展 | 当前清单打印 / Markdown / CSV；`隐藏已备` 开关（本地记住）；生成菜单带 海边 / 爬山 / 亲子 / 商务 场景；费用页导出 CSV | 浏览器检查（纯前端） |
| **B9** | 确认信息直填（TREK Booking import 的轻量版） | P2 扩展 | 交通页提示「从确认短信导入」；对话粘贴 12306/机票确认文本或上传文本/截图 → 智行先复述已识别/缺失字段 → 用户确认后调 `transport.edit(save_booking)`；只取原文、不编造 | 浏览器/对话手测 + SYSTEM 规则审查 |
| **B10** | **一天的顺路排序**（TREK `optimizeRoute`：最近邻 + 2-opt） | P2 扩展 | 天菜单「顺路排序」；行菜单「锁定 / 解锁顺序」；只重排未锁定景点（餐/备注/住宿不动，锁定项留在原槽位）；入住酒店作起终点锚点；**直线距离优化**，排完走既有 `recalc` 重算真实通勤/时刻；有净收益才改，否则「已经顺路」；可撤销；工具 `itinerary.sort_day` | 单元测试 6 + AC-115 + 浏览器检查（落地时追加，工具数 14→15） |
| **B11** | **清单模板库 + 箱包重量**（TREK packing templates / bags） | P2 扩展 | 用户级模板 `list_templates`（把当前 tab 另存为模板、套用去重、删除；模板不含勾选态）；`plan.lists.bags` 箱包（名称、限重、颜色）；条目 `bag_id` + `weight_g`（单件克重）；按 `weight_g × qty` 汇总总重/分箱重，超限提示；删箱包自动解绑；套用/保存模板也可对话 | 单元测试 2（lists 扩到 ≥13）+ AC-116/117 + 浏览器检查 |
| **B12** | **实际花费多币种 + 冻结汇率**（TREK Costs 的 `currency` + `exchange_rate`，汇率 Frankfurter） | P2 扩展 | 费用记账可选 11 种币种（默认 CNY）；外币入账时取/手填汇率并冻结（`rate` = 1 外币折 CNY），之后汇率变动不改旧账；汇总/分类对照/预算进度仍折成人民币；预算与预计保持人民币不变；`GET /api/fx`（缓存 + 失败可手填）；CSV 增加原币/汇率列；对话外币记账（工具自动取不到就让用户给） | 单元测试 7（新增 `test_fx.py` ≥5；costs 扩到 ≥14）+ AC-118/119 + 浏览器检查 |

### 2.2 明确不做（本轮）

- 顶栏不加「预订 / 文件 / 协作 / 日志 / 旅游」：预订随交通页，攻略与 ICS 留在原「导出」入口。
- 不做多人协作 / 实时同步、多人分账结算（AA、谁欠谁）、收据 OCR 记账、EML/PDF/PKPass 确认单解析。
- 不做真实下单、支付、改签、实时票价查询：大交通 `price` 仍是用户填写的记录，费用是用户自报的账。
- 不做「我的地点收藏清单」；`Lists` 只指行李清单与行前待办；B11 只做单用户模板库（无管理员共享模板、无可见性分级/成员分箱）。
- **B10 口径**：不引入路网距离矩阵（OSRM 逐对请求会触发限流），只用直线距离做排序目标；不自动改住宿、三餐、备注；不承诺全局最优（2-opt 是局部改进）；不自动跨天挪点。
- **B11 口径**：箱包不做成员分配、颜色只存预设色值、不做箱包模板；重量单位统一克，仅在手填重量时参与汇总，缺省 0（不按品类估算，避免编数据）。
- **B12 口径**：只支持**实际花费**多币种；行程预计、预算、`grand_total` 与体检仍为人民币；不支持用户自定义币种/汇率 API；不做历史汇率回溯与自动重算汇率；汇率取不到时手填，不静默回退成 1 或离线固定值。支持币种：`CNY / USD / EUR / JPY / HKD / GBP / THB / SGD / KRW / MYR / AUD`。
- 不把费用 / 清单写进只读分享页与攻略文件（保持现有交付物不变）。
- 不引入 pytest、前端框架、构建工具；保持 `python server.py` 零依赖可跑。
- 不改现有地图绘制与通勤里程口径（`recalc` 的 OSRM/估算逻辑不动），不改住宿（`plan.hotel`）与三餐编辑方式。
- 不新建除 `list_templates` 以外的新表，不改 `trips` 表结构；其余数据仍在 `plan_json`。

### 2.3 优先级、进入条件与砍单顺序

**分层**

1. **承诺范围（P0）**：B1–B6 核心四页 + 三工具 + 测试文档发布；**P1**：B7 预订↔费用联动。
2. **扩展池（P2）**：按以下顺序逐个落地，**未完成整项回 backlog，不许半接线**（半成品开关/占位按钮不入主干）：
   - **B10 顺路排序（1.1 人天）→ B12 多币种/汇率（1.3 人天）→ B11 模板库/箱包重量（1.6 人天）→ B9 确认短信直填（0.2 人天）→ B8 导出/隐藏已备/费用 CSV（0.4 人天）**
   - 说明：B8/B9 成本最低，但属于体验加分；B10–B12 是用户明确要求写入的 TREK 特性，排序在前。若实际执行中发现时间更紧，可把 B9/B8 提前作为「低成本收尾」做掉，再决定是否开启大项。
3. **进入条件**：核心 B1–B7 的验收全绿、无阻塞缺陷、不在修复 hotfix 中，且负责人确认当块 3 小时内能形成完整闭环（后端 + 单测 + 验收/浏览器检查）才开始下一项；否则不开启。
4. **时间检查点**：12-19 18:00 统一评审扩展池完成度；12-20 12:00 **硬冻结**，未完成项整项回滚到 `main` 之外的分支并在博客写 backlog。
5. **砍单顺序（从尾往头砍）**：B8 → B9 → B11 → B12 → B10；再往内砍 B7（P1，仅在核心告急时）。**绝不能砍**：既有 102 项验收全绿；单元测试一条命令跑通；旧行程兼容；四页可切换；费用记账与清单勾选落库；P0 四项（B1–B4 核心）。
6. **容量账（必须如实告知）**：5 个完整工作日 × 4 人 × 3h ≈ 20 人天；P0 + B7 已约 19.7 人天；扩展池 B8–B12 约 4.6 人天，全量约 24.3 人天，**超出可得容量**。因此扩展池只按「能提前收口就做、做不完如实写没做」执行，不靠加班假设计划可行。

---

## 3 信息架构与交互

### 3.1 顶栏与路由

**桌面顶栏（≥901px，一行）**

```
[☰] [智] 泉州 · 2 天  12-20 起 · 预算 ¥1200 · 已排 ¥860     [行程] [交通] [费用] [清单]     [撤销] [体检] [对比] [导出] [分享] [☾]
```

- 页签居中，激活态为深色胶囊（对齐参考截图：深底白字；暗色主题下反相）。用 `role="tablist"` / `role="tab"` / `aria-selected`。
- 左侧历史按钮与标题保留现有 `#btn-trips`、`#trip-title`、`#trip-sub`；右侧保留现有按钮与 `id`（`#btn-undo`、`data-act=health|compare|export|share`、`#theme-toggle`），**不改 id、不改 data-act**，避免破坏既有 AC-91 与浏览器脚本。
- 四个页签：`行程`(`data-tab="plan"`)、`交通`(`transport`)、`费用`(`costs`)、`清单`(`lists`)。HTML 容器 id 固定：`tab-plan / tab-transport / tab-costs / tab-lists`。
- **hash 路由**：`#plan`（默认，空 hash 规范化成 `#plan`）、`#transport`、`#costs`、`#lists`；`hashchange` 切换页签；切换不重建地图（`#stage` 保留，仅切换 `hidden`），回到行程页时 `S.map.invalidateSize()` 一次。
- `<main class="page" id="page-transport|costs|lists" hidden>` 与 `#stage` 同级；页面内容最大宽度 1080px 居中，整页滚动，底部留 112px 避让对话胶囊。
- 无行程时：`行程` 页照旧显示 `.empty-stage`；其他三页在页面内显示空态卡「还没有行程。先让智行排一份，再来这里配交通 / 记账 / 列清单」+ 按钮「去排行程」（切回 `#plan` 并聚焦输入框）。
- 底部对话胶囊 `.pill-dock` 四页常驻；`renderTop()` 按当前页签改 `#pill-input` 占位：
  - 行程：`说一句：把第二天下午换成室内`
  - 交通：`说一句：第二天改成打车，回程改高铁`
  - 费用：`说一句：记一笔，午饭 68 元`
  - 清单：`说一句：帮我列一份 2 天行李清单`
- 移动端（≤900px）：顶栏改为两行——第一行保留「历史 / logo / 标题 / 主题」，第二行是横向可滚动的四页签；`.mtabs` 只在行程页显示；页面底部 padding 避让胶囊。不得破坏现有 `stage.m-days/m-map/m-places` 逻辑。

**文件与职责边界**

- `static/planner.js` 继续负责状态、渲染调度、撤销/保存、行程页、住宿/预订弹层；**只由王尉人修改**。
- 新增 `static/page-transport.js`、`static/page-costs.js`、`static/page-lists.js`，各自注册到 `window.ZXPages`；新增 `static/pages.css`（王尉人）、`static/page-lists.css`（封超）。
- `planner.js` 末尾暴露最小桥 `window.ZX`（供三个页面模块使用，页面模块不得直接改 `S.plan` 以外的私有变量）：
  - 读：`S`、`esc(s)`、`money(n)`、`toast(msg)`、`api(path, opts)`
  - 改与存：`edit(fn, immediate)`（走行程 PATCH）、`editSection(section, fn)`（`costs` / `lists`，走专用接口，不触发重算）、`flushSave()`、`undo()`
  - 弹层与既有 setter：`openBookingSheet(id)`、`newBooking(kind)`、`deleteBooking(id)`、`setTransport(mode)`、`setDayMode(dayIdx, mode)`、`setLegMode(dayIdx, seq, modeOrEmpty)`、`setHotelLegMode(dayIdx, modeOrEmpty)`（后四个内部复用现有 `edit`/保存逻辑）
  - 渲染与导航：`renderAll(fit)`、`gotoTab(tab, focus?)`
- 新页面模块接口：`ZXPages.transport = { render(), bind() }` 等；`renderAll()` 每次按当前页签调用对应 `render()`；`bind()` 在启动时调用一次（事件委托在页面容器上）。

### 3.2 行程页改动：交通只读化 + 跳转

**原则：行程页不再编辑任何交通项，只展示结论；点一下跳到交通页对应位置并高亮 2 秒。**

| 现有元素 | Beta 行为 |
|---|---|
| 每天天头 `modeBar` 五格、左栏顶部整趟 `modeBar` | 删除分段控件。左栏顶部改为只读摘要条：`市内 公交 · D2 打车 · D3 自驾  → 去交通页`（点击跳 `#transport`）；每天天头只显示生效方式小字（如 `市内：公交`），点击跳交通页该天 |
| 行间通勤胶囊 `.leg`（线—胶囊—线） | 保留外观与「估」标，改为只读：点击跳 `#transport` 并滚动到对应路段行；`title="去交通页修改"` |
| 酒店往返段 `.hleg` | 保留显示与「估」标，改为只读跳转；不再弹 `hotelLegMenu` |
| 大交通卡 `bookingCard` / 空位「＋去程」`emptyBookingCard` / `data-newbk` | 保留只读卡面（方式、站点、时刻、状态、票价、代码），点击跳 `#transport` 并高亮对应段；移除行内编辑/新增；空位不显示「＋」，改为一行小字「城际交通在交通页添加 →」 |
| 左栏底部预算条 `#cost-bar` | 保留只读摘要（总数、预算、四类），整块可点跳 `#costs` |
| 住宿胶囊「住这 / 加住宿」`openStaySheet` | **保留可编辑**（住宿不属于交通） |

实现注意：

- 页面跳转携带焦点：`S.transportFocus = {day: n, type: "day"|"leg"|"booking"|"hotel", id?}`；切到 `#transport` 后 `render()` 自动滚动到对应元素并加 `.zx-flash`。
- 旧函数 `legMenu` / `hotelLegMenu` 不再从行程页触发；其「设置某段方式」逻辑由交通页用 `ZX.setLegMode` / `ZX.setHotelLegMode` 承担（如保留旧函数必须保证无死引用）。
- 删除 `data-mode` 按钮后，检查 `bindUI` 里 `.mb-seg` 分支不会误触；`keydown` 对 `.spot` 的回车行为保持不变。

### 3.3 交通页（`#transport`）

```
┌ 交通   城际 2 段（待订 1 · 票价 ¥612）· 市内默认 公交 · 市内预估 ¥90   [从确认短信导入] [＋ 城际段]
├ 城际交通 ───────────────────────────────────────────────────────────────
│ D1 12-20 周日  ┌────────────────────────────────────────────────────┐
│               │ [高铁] 泉州 → 厦门   08:12–08:45  ●已确认  G1651  ¥52 │ ✎ 删
│               │ 二等座 · 旅客 1 人 · 无中转                              │
│               │ 已记支出 ¥52（来自预订）→ 去费用页看                    │
│               └────────────────────────────────────────────────────┘
│ D2 12-21 周一  ┌────────────────────────────────────────────────────┐
│               │ [飞机] 厦门 → 广州   18:30–19:55  ○未订  3U8001  ¥560 │ ✎ 删
│               │ 旅客 2 人 · 中转 1 段（厦门→长沙→广州）· 附件 1          │
│               │ [ 记为实际支出 ¥560 ]                                   │
│               └────────────────────────────────────────────────────┘
├ 市内交通（每天怎么走） ─────────────────────────────────────────────────
│ 整趟默认   [步行] [公交●] [地铁] [打车] [自驾]   未单独指定的天与路段都跟这里
│ ┌ D1 12-20 周日 · 当天：公交（继承整趟） ────────────────────────────────┐
│ │ 当天方式  [跟随整趟●] [步行] [公交] [地铁] [打车] [自驾]               │
│ │ 路段                         方式              用时   里程    来源     │
│ │ 住处 → 开元寺                  [跟随当天 ▾]     18 分  3.2 km  路线     │
│ │ 开元寺 → 西街                  [跟随当天 ▾]     6 分   0.4 km  路线     │
│ │ 西街 → 住处                    [跟随当天 ▾]     15 分  2.6 km  路线     │
│ └────────────────────────────────────────────────────────────────────┘
│ 脚注：步行 / 自驾 / 打车走真实路网（OSRM）；公交 / 地铁为按速度估算并标「估」；
│       城际票价是你填写的记录，不代表已下单。
```

**城际交通区**

- 数据来源：`plan.bookings`（现有结构，经 `bookings.ensure` 归一化）。按 `day` 升序、同天按 `depart` 升序；`kind` 标签：`in`=去程、`out`=返程、`x`=城际段。
- 卡片显示：所属天与日期、交通方式图标、`from → to`、`depart–arrive`（缺则「时刻未填」）、状态胶囊（未订 / 已确认 / 已取消）、车次/航班号、座位、票价（`¥0` 不显示或「票价未填」）、旅客数、附件数、中转段摘要（有 `segments` 时列出每段起讫与时刻）。
- 操作：
  - `＋ 城际段` → 调 `ZX.newBooking("x")`；首尾空位给「＋ 去程」「＋ 返程」（调用 `newBooking("in"|"out")`）。
  - 卡片「编辑 / 点卡片」→ `ZX.openBookingSheet(id)`（复用现有预订式表单：全部字段、状态、旅客、附件、中转段、所属天 `day`）。
  - 删除 → 二次确认后 `ZX.deleteBooking(id)`（实现在 planner.js 里调 `edit` 删除并 `saveNow`；若现有无此函数则补一个 8 行函数）。
- 状态修改、改归属天、改时刻后，仍走整份 `PATCH /api/trips/{id}` → `recalc.recompute` → 约束（首日到达时间、末日返程截止）与地图路线自动更新。
- **预订 ↔ 费用联动（B7，参考 TREK `BookingCostsSection`）**：卡片底部根据 `plan.costs.items` 中是否存在 `booking_id === b.id` 显示：
  - 没有且 `b.price > 0`：按钮 `记为实际支出 ¥{price}`；点击调 `ZX.editSection("costs", ...)` 追加一笔 `category: "交通"`、`title: "去程 高铁 G1651 泉州→厦门"`（由 `kind/mode/code/from/to` 拼，缺则用「城际交通」）、`amount: b.price`、`day: b.day`、`booking_id: b.id`；成功后按钮变「已记支出 ¥X（来自预订）」，再次点击跳 `#costs` 并高亮该行。
  - 没有且 `b.price == 0`：不显示按钮（或禁用，`title="先在编辑里填票价"`）。
  - 已关联：显示 `已记支出 ¥{cost.amount}（来自预订）→ 去费用页看`；若 `cost.amount !== b.price` 追加小字 `票价 ¥{b.price}`，不自动改账。
  - 规则：**一次复制，之后各自独立**；一条预订最多挂 1 笔（重复点击不新建，只跳转）；删预订只解绑（费用保留、`booking_id` 清空）；删费用后按钮恢复；门票餐费等其他记录不受影响。
- **确认信息直填（B9，参考 TREK Booking import 轻量版）**：
  - 页头 `从确认短信导入` 按钮：展开底部对话面板并聚焦胶囊输入框（不切走页面），旁边一行轻提示「粘贴 12306 / 机票确认短信或邮件文字，我帮你填成城际段」。
  - 不走专用接口：用户把确认文字粘进对话（或上传 `.txt` / 现有图片附件），模型按 SYSTEM 规则先抽取字段、**复述「已识别字段 + 缺失字段」并询问是否确认**；用户确认后才调 `transport.edit(action="save_booking")`。
  - 只认原文：缺失的时间/车次/价格留空，绝不编造；住宿确认单不自动填（回复说明去行程页「住宿」里手填）；无模型 Key 时按钮只提示「需配置模型后可用，也可手动添加」，不影响手动添加。
- 空态：无 booking 时显示「还没有城际交通。加上去程和返程，行程的首尾时间会按车次自动收紧；有 12306 / 机票确认短信也可以直接粘进下方对话框」+ 两个按钮。
- 页签摘要条：`城际 N 段（已确认 a · 未订 b · 已取消 c，票价合计 ¥X，已取消不计）`；`市内默认 X · 市内预估 ¥Y`。

**市内交通区**

- 整趟默认：五个模式按钮 `步行 / 公交 / 地铁 / 打车 / 自驾`（常量 `LOCAL_MODES`，与现有 `modeBar` 一致）；点选调 `ZX.setTransport(mode)`（**不动已单独覆盖的天/段**，toast 沿用现有文案）。
- 每天一块（折叠默认展开）：
  - 头部：`D{n} {日期} 周X · 当天：{生效方式}（继承整趟 / 本天单独设）`。
  - 「当天方式」：`跟随整趟` + 五模式按钮；点「跟随整趟」或点当前整趟模式 = 清空 `day.transportation` 回到继承（沿用 `setDayMode` 语义）；选其他 = 写入当天覆盖。
  - 路段表：按行程时间顺序列出
    - 酒店往返段（`day.hotel_leg` 存在时）：`住处 → 首站`、`末站 → 住处`；一个下拉同时控制两段（`day.hotel_mode`：`跟随当天` / 五模式）。来源列按 `day.hotel_leg` 两段的自适应标注合并显示（有「估」则标）。
    - 景点间路段：相邻两个未 `skipped` 的景点/餐/备注行之间，当 `transit_min || transit_km` 有值时一行：`A → B`；下拉值 `跟随当天` / 五模式（`transit_manual`）；显示 `transit_min` 分、`transit_km` km、来源：`transit_estimated` 为真标「估」，否则标「路线」。
  - 下拉选项变化：匹配当前继承值则清空覆盖（继承），否则写覆盖；调 `ZX.setLegMode` / `ZX.setHotelLegMode`（内部 `edit(..., true)` 立刻保存并让服务端重算）。保存期间禁用该页控件避免连点。
  - 当天无路段：显示「这天没有需要通勤的路段（先加景点或住宿）」。
- 页脚口径说明固定文案（见上图）；数字来自 `plan.summary.transport_cost` 与每个 `booking.price`。

**边界与校验**

- 所有编辑仍以 `S.plan` 为单一事实源；重算只在服务端 `PATCH /api/trips/{id}` 做，前端不算时间。
- 无行程 / 行程只有 1 天 / 无住宿 / 无城际：都有对应空态或省略块，不报错。
- 重算把某天点位移出（`skipped`）时，路段表随 `S.plan` 重绘自动消失。
- 金额以人民币元显示；日期时间缺失用「—」占位，不编造。

### 3.4 费用页（`#costs`）

```
┌ 费用 ────────────────────────────────────────────────────────────────┐
│ ┌ 总预算 ───┐ ┌ 预计花费 ─────┐ ┌ 已记录 ──┐ ┌ 剩余预算 ──┐            │
│ │ ¥1,200 ✎ │ │ ¥1,042（含城际）│ │ ¥286     │ │ ¥914      │            │
│ └──────────┘ └────────────────┘ └──────────┘ └────────────┘            │
│ 预算使用  [预计 87% ▓▓▓▓▓▓▓▓▓░]  [已记录 24% ▓▓░░░░░░░░]                │
│                                                                      │
│ 分类对照          预计        实际        差额                         │
│ 门票              ¥80         ¥58         −¥22                         │
│ 住宿              ¥520        ¥0          −¥520                        │
│ 餐饮              ¥300        ¥168        −¥132                        │
│ 交通              ¥142        ¥60         −¥82                         │
│ 购物 / 其他        —           ¥0          —                           │
│ 合计              ¥1,042      ¥286                                     │
│                                                                      │
│ 记一笔  [¥ 金额] [餐饮 ▾] [D2 ▾] [名称/备注 ______________]  [记下]   [导出 CSV]
│ 已记录（3）                                                            │
│ D2 12-18  餐饮  姜母鸭午饭                 ¥68   ✎  🗑                 │
│ D2 12-18  交通  [来自预订] 去程 高铁 G1651  ¥52   ✎  🗑                 │
│ 未指定天   门票  开元寺门票                ¥58   ✎  🗑                 │
│ 脚注：预计 = 行程排程估算（门票取高德人均，多数为空；住宿为估算或实时报价；
│       市内交通公交/地铁为估算）+ 城际票价（未取消的 booking.price）。
│       实际 = 你手动/对话记录的花费，仅记账，不代表已支付或已核验。        │
└──────────────────────────────────────────────────────────────────────┘
```

**口径定义（必须与实现一致）**

- 预算：`plan.summary.budget`（可为空）。页面顶部 ✎ 可改，改后调 `PATCH /api/trips/{id}/costs`（body 带 `budget`），服务端更新 `summary.budget`、`summary.budget_ok`。
- 预计（planned）：
  - 门票 = `summary.ticket_cost`
  - 住宿 = `summary.hotel_cost`
  - 餐饮 = `summary.food_cost`
  - 交通 = `summary.transport_cost`（市内） + `intercity`，其中 `intercity = Σ booking.price`（`status != "cancelled"`）
  - 合计 = `summary.total_cost + intercity` = **`summary.grand_total`**；`summary.total_cost` 仍保持四拆合计不变（兼容旧断言与攻略文件）。
- 实际（actual）：`plan.costs.items` 按 `category` 汇总，类别固定 `餐饮 / 住宿 / 交通 / 门票 / 购物 / 其他`；按 `day` 分组（`day` 为 `null` 归「未指定天」）。
- 进度：预计占比 = `planned.total / budget`；已记录占比 = `actual.total / budget`；超 100% 条形变警示色并显示「已超出预算 ¥N」/「预计超出预算 ¥N」。预算为空时显示「未设预算」且不画条形。
- 分类对照：六行固定顺序（门票、住宿、餐饮、交通、购物、其他）；「购物 / 其他」预计列为 `—`；差额 = 预计 − 实际（仅对有预计的类显示，正数正常、负数标红「超」）。合计行对齐。
- 行程体检 `OVER_BUDGET` 与 `budget_ok`：改用 `grand_total` 判定（`summary.grand_total` 缺失时回退 `total_cost`），避免城际票价漏算；AC-80B 仍会命中。

**记一笔（实际花费）**

- 快速表单字段：
  - 金额：必填，> 0，≤ 999999，最多两位小数；空/0/负数/非数字 → 行内红字提示，不发请求。
  - 分类：六选一，默认「餐饮」。
  - 归属天：`未指定` / `D1`…`Dn`，默认当前最后一天？**默认「未指定」**，避免猜错；下拉选项来自 `plan.days`。
  - 名称/备注：可空，空则默认用分类名（如「餐饮」），最长 40 字。
- 列表：按天分组（D1…Dn，最后「未指定天」），每组小计；行内 ✎ 展开行内编辑（金额/分类/天/名称），🗑 二次确认后删除；改动后 400ms 防抖保存（`editSection("costs", fn)`），顶部数字与对照表即时重算（本地先算一份或等接口返回，以接口返回为准）。
- **来自预订的条目**：`booking_id` 非空的行在名称前显示 `[来自预订]` 小标，点击跳到 `#transport` 并高亮对应 booking；可正常编辑/删除，删除后仅此账目消失，不影响预订。
- **导出 CSV（B8，参考 TREK `buildCostsCsv`）**：右上角 `导出 CSV` 下载 `费用-{目的地}-{YYYYMMDD}.csv`，列：`日期, 天, 分类, 名称, 金额, 备注, 来源`（来源：预订 / 手动）；UTF-8 带 BOM（Excel 中文不乱码），字段含逗号/引号/换行时按 CSV 规则转义；纯前端生成，不调后端。
- 空态：「还没有记账。旅途中每花一笔就记一下，右边立刻能和预算对上」+ 聚焦金额输入框。
- 分类颜色/图标沿用现有分类色板，不新增图形库。

**保存与返回**

- `PATCH /api/trips/{id}/costs`，body `{ "costs": { "items": [...] }, "budget": 1200 | null }`（`budget` 字段省略=不改）。返回 `{ok, plan, costs: <summary>, change}`；前端用返回的 `plan` 回填 `S.plan`，**不触发** `recalc.recompute`，行程时刻不变。

### 3.5 清单页（`#lists`）

```
┌ 清单   已备 6/14  ▓▓▓▓▓▓░░░░░ 43%     [场景 ▾][智能生成初稿] [导出 ▾] [清空已完成] ┐
│ [ 行李清单 8/14 ] [ 行前待办 2/5 ]                 ☐ 隐藏已备（已隐藏 3 项）        │
│ 快速添加  [添加一项，回车保存 ______________________] [分类 ▾]              │
│                                                                            │
│ 证件  1/2                                                                  │
│ ☑ 身份证                ×1                        [负责人 ▾]         🗑    │
│ ☐ 学生证                ×1   [推荐]               [负责人 ▾]         🗑    │
│ 电子  0/3                                                                  │
│ ☐ 手机充电器            ×1   [推荐]               [负责人 ▾]         🗑    │
│ ☐ 充电宝                ×1   [推荐]               [负责人 ▾]         🗑    │
│ 洗护  0/3                                                                  │
│ ☐ 牙刷牙膏              ×1   [推荐]                                    🗑  │
│ …                                                                          │
│ 脚注：带「推荐」的是按天数、天气与行程生成的初稿，可改可删；
│       清单只做提醒，不联网核验证件/票务，也不代表已预订任何服务。            │
└────────────────────────────────────────────────────────────────────────────┘
```

**结构**

- 内部分段控件两个 tab：`行李清单`（`packing`）、`行前待办`（`todo`）；每个 tab 显示各自进度。
- 两类清单共用一套条目结构；差异在预设分类：
  - 行李分类：`证件 / 衣物 / 电子 / 洗护 / 药品 / 其他`
  - 待办分类：`预订 / 证件 / 交通 / 住宿 / 行程 / 其他`
- 按分类分组展示，顺序按上面预设；空分类不显示（除当下正在添加）。组头显示 `分类 done/total`。
- 顶部总进度 = 当前 tab 的 `done / total` 百分比（无条目 0%）。
- 条目行：复选框（大点击区）、文本、`×数量`（>1 时显示）、`[推荐]` 小标（`auto: true` 且未改动时）、负责人下拉（选项：`未指定` + 去重后的 `booking.travelers` + `我`，允许保留历史自定义值）、删除 🗑。
- 快速添加：输入框回车或点「添加」；分类下拉默认当前最后操作的分类，首次为该 tab 第一个分类；空文本不提交；同名（trim 后完全相同）已存在则聚焦已有行并 toast「已经有这一项了」。
- 行内：点击文本可编辑（`contenteditable` 或弹小输入框，二选一实现时固定为**行内输入框替换文本**，回车保存、Esc 取消）；数量在编辑中修改。
- 「清空已完成」：仅删除当前 tab 中 `done: true` 的条目，二次确认。
- 「智能生成初稿」：调 `POST /api/trips/{id}/lists/generate`，body `{kind: 当前 tab, tags: [场景], travelers: []}`；按钮一次生成当前 tab；完成后 toast「已加入 N 项（按雨天 / 保暖 / 海边…），已有项不重复」，无新增则「清单已够全，没有新增」。生成期间按钮禁用。
- **场景下拉（B8，参考 TREK 模板/标签）**：生成按钮左侧 `<select>`：`按行程智能生成`（空）、`海边`、`爬山`、`亲子`、`商务`；非空时把它作为 `tags` 传给同一生成接口（海边→泳衣/拖鞋，爬山→运动鞋/登山杖，亲子→儿童证件/儿童药，商务→笔记本电脑/充电器/正装/名片），不新增接口。
- **导出（B8，参考 TREK `PackingExportMenu`）**：页头 `导出 ▾` → `打印` / `下载 Markdown` / `下载 CSV`（当前 tab）：
  - 打印：`window.print()` + `@media print` 样式，只打印当前 tab 的标题（`智行 · 泉州 2 天 · 行李清单`）、进度、分类分组与 `☑/☐` 状态，隐藏顶栏、胶囊与其他页签元素；不依赖新窗口，打印失败时提示改用 Markdown。
  - Markdown：`- [x] 身份证（×1，负责人：我）` 列表，含分类标题与进度；文件 `清单-{目的地}-{行李|待办}-{YYYYMMDD}.md`。
  - CSV：列 `分类, 条目, 数量, 已备, 负责人, 备注, 来源`（来源：推荐 / 手动），UTF-8 带 BOM；文件名同上后缀 `.csv`。
- **隐藏已备（B8）**：`☐ 隐藏已备` 勾选后隐藏当前 tab 中 `done: true` 的行（不删除），并显示「已隐藏 N 项」；偏好存 `localStorage("zx-hide-done")`；进度数字仍按全部条目算。
- 空态：每个 tab 为空时展示说明 + 「智能生成初稿」按钮；行前待办空态提示可生成「未订交通 / 未订住宿」待办。

**生成规则（`lists.suggest(plan, kind, opts)`，纯函数、可单测）**

输入：`plan`（含 `days`、`weather`/`tmin`/`tmax`/`rain_prob`、`bookings`、`hotel`、`interests`、`days_count`、`start_date`）与 `opts = {tags?: [str], travelers?: [str]}`。输出候选条目 `{kind, text, cat, qty, note?}`，再经 `merge` 去重写入。

- **行李 · 基础（固定推荐，缺省去重后加入）**
  - 证件：`身份证`（qty 1）；`少量现金 / 银行卡`
  - 电子：`手机充电器`；`充电宝`；`数据线`
  - 洗护：`牙刷牙膏`；`毛巾`；`防晒霜`
  - 药品：`常用药`；`创可贴`
  - 其他：`纸巾`；`水杯`
  - 衣物：`换洗衣物（{max(1, days_count-1)} 套）`（3 天及以上写成 `换洗衣物（{days_count-1} 套）`；1–2 天写 `换洗衣物（1–2 套）`）
- **行李 · 天气触发**（扫描所有天的 `weather` 文本、`rain_prob`、`tmin`、`tmax`；null 视为未知不触发）
  - 任一天 `rain_prob ≥ 60` 或 `weather` 含「雨」→ `雨伞或雨衣`、`防水鞋套`（note：`行程有雨天`）
  - 任一天 `tmin ≤ 10` → `保暖外套`（note：`最低 {min}℃`）
  - 任一天 `tmax ≥ 30` → `遮阳帽`（note：`最高 {max}℃`）
  - `weather` 含「雪」→ `防滑雪地靴`、`手套围巾`
- **行李 · 行程 / 标签触发**（`tags` 与 `plan.interests` 合并，包含关键词即触发）
  - `爬山 / 徒步 / 登山` → `舒适运动鞋`、`登山杖`
  - `海滨 / 海岛 / 海边 / 玩水` → `泳衣`、`拖鞋`
  - `温泉` → `泳衣`
  - `拍照 / 摄影` → `相机 / 备用电池`
  - `亲子 / 带小孩` → `儿童证件`、`儿童常用药`
  - `商务 / 出差` → `笔记本电脑`、`充电器`、`正装 / 衬衫`、`名片`
  - `购物` → `折叠购物袋`
- **行前待办**
  - 固定：`核对身份证与车票/机票信息`（cat 证件）；`把行程发给同行人`（cat 行程）
  - 遍历 `bookings`（排除 `cancelled`）：
    - `status == "todo"` → `预订{去程|返程|城际}{mode}：{from} → {to}`（cat 预订）；`from/to` 为空则写「确认交通票务」
    - `status == "confirmed"` 且有 `confirm` → `保存{去程|返程|城际}确认号：{confirm}`（cat 行程）；无确认号不生成
  - 没有 `hotel.name` → `预订住宿`（cat 住宿）；有 `hotel.name` 且 `hotel.confirm` 为空 → `确认住宿订单`（cat 住宿）
  - 任一天 `rain_prob ≥ 60` → `出发前 1 天再看一次天气，调整雨具和衣物`（cat 行程）
- **合并规则**：按 `kind` 内 `text.trim()` 完全相等判重；已存在则跳过（保留用户已改的 `done` / `assignee`）；新增项 `auto: true`、`done: false`、`assignee` 为 `travelers` 长度恰为 1 时填该人，否则空；重新生成会补回已被删除的推荐项（页面脚注说明「生成会补回推荐项」）。
- 上限：每类 100 条；超出丢弃并返回 `skipped` 计数。

### 3.6 扩展池交互（B10–B12；未开工时页面上不得出现任何入口或占位按钮）

#### 3.6.1 一天的顺路排序（B10）

- **入口**：行程页天头 `⋯` 菜单新增 `顺路排序（按直线距离）`；行菜单新增 `锁定顺序` / `解锁顺序`。已锁定行在时间药丸旁显示小锁图标（`title="顺序已锁定，顺路排序不会移动它"`）。
- **点击「顺路排序」**：
  1. 当天未 `skipped` 且未锁定的景点 `< 2` → toast「至少需要 2 个未锁定的景点才需要排序」，不发请求。
  2. 否则先 `pushHist()`，调 `POST /api/trips/{id}/sort-day` body `{day: n}`；请求中禁用该项（防连点）。
  3. 返回 `changed: true`：以返回的 `plan` 替换 `S.plan`（保留折叠状态，清空 `S.sel`），toast `已按顺路重排：直线距离少约 {saved_km} km；时刻与通勤已按真实路网重算`。
  4. 返回 `changed: false`：不写库、不替换 `plan`，toast `顺序已经比较顺路，没有调整`；撤销栈回退（不留下空撤销）。
  5. 失败：toast 原因，`plan` 不变，撤销栈回退。
- **撤销**：排序前压入的整份 `plan` 快照在撤销时按整份 `PATCH` 保存（`days` 变了 → 服务端重算回原时刻），与现有拖拽撤销同一路径。
- **锁定**：点击行菜单 `锁定顺序` → `ZX.edit(function(){ a.order_locked = true; }, true)`（整份 PATCH，服务端归一化保留该布尔；`false` 时删除字段）。排序只重排未锁定景点，**锁定景点留在原来的顺序槽位**，未锁定景点按优化结果依次填回未锁定槽位；三餐、备注的槽位完全不动。
- **算法口径（与 TREK 的差异写在提示和文档里）**：
  - 以当天住处（`day.hotel_coord`，否则 `plan.hotel` 坐标）为起/终点锚点（有住处时是回到住处的闭环）；无住处则按开放路径。
  - 对可动景点坐标算球面直线距离（复用 `schedule.distance_km`），**最近邻**生成初始顺序 → **2-opt** 反复翻转子段直到不能再缩短；`2-opt` 不改变首尾锚点。
  - 只有直线总距离减少 `≥ 0.2 km` 才落库；否则 `changed:false`。**不调 OSRM 距离矩阵**（避免逐对请求限流），实际通勤/时刻仍由 `recalc.recompute` 按既有真实路网/估算口径重算，界面上的「路线 / 估」标记不变。
  - 不挪三餐、不改三餐时刻槽、不改住宿、不跨天、不动 `skipped` 点位；不保证全局最优。
- **对话**：用户说「第二天太绕了，帮我顺路排一下」→ 调 `itinerary.sort_day(edit_token, day=2)`（见 §4.4）；回复只说是否调整、省了多少直线公里、时刻已重算；**不能**说「按实时路况优化」；无改善就说「本来就比较顺」。

#### 3.6.2 清单模板库与箱包重量（B11）

**模板库（用户级，跨行程复用）**

- 清单页 tab 栏右侧加 `模板 ▾` 按钮，弹出菜单：
  - 当前 tab（`packing` / `todo`）的用户模板列表行：`{名称}（{n} 项） [套用] [删除]`；空态「还没有模板。把一份整理好的清单存成模板，下次一键套用」。
  - 底部 `＋ 把当前清单存为模板` → 行内输入模板名（1–20 字）+ 保存 / 取消；保存调 `POST /api/trips/{id}/lists/templates` body `{name, kind}`；服务端从当前行程该 tab 取条目快照（只存 `text / cat / qty / weight_g / note`，不存 `done / auto / assignee / id`）；同名同 kind 覆盖旧模板（toast「已更新模板」），否则新增（`已存为模板「XX」，共 N 项`）。
- `套用` 调 `POST /api/trips/{id}/lists/apply-template` body `{template_id}`：按 `text.trim()` 去重合并进当前行程该 tab，新条目 `done:false, auto:false, assignee:""`，保留模板里的 `cat / qty / weight_g / note`；已有同名条目不动（保留用户已改的数量/勾选）。toast `已加入 N 项，跳过重复 M 项`；返回更新后的 `plan` 并重绘。
- `删除` 二次确认 → `DELETE /api/list-templates/{id}`；仅本人模板可删；删除后菜单刷新。
- 模板数据在 SQLite 表 `list_templates`（见 §4.1），**不随行程分享/导出**；模板条目上限同清单（100 条/模板），模板总数每用户 ≤ 50。

**箱包与重量（仅 `packing` tab；`todo` 不显示）**

- 数据：`plan.lists.bags = [{id, name, limit_g, color}]`；`packing` 条目新增 `bag_id`（`""` = 未分箱）、`weight_g`（单件克重，0 = 未填）。
- UI（清单页 tab 下方一条横向概览 + 行内编辑字段）：
  - 概览条：`未分箱 {n} 件 · {x} kg` + 每个箱包 chip：`{name} {used}/{limit} kg`（`limit_g=0` 时只显示 `{used} kg`；超限 chip 加警示色与 `超 {diff} kg`）+ `＋ 箱包`。
  - `＋ 箱包` → 行内小表单 `[名称] [限重 kg，可空] [颜色点] 保存 / 取消`；上限 8 个；名称 1–20 字、不可重名；`limit_g` 为空/0 = 不限，否则 `500–50000` 克（小数 kg 转克取整）。
  - 点 chip → 编辑该箱包（改名/改限重/删除，删除二次确认）。删除箱包：其条目 `bag_id` 清空回未分箱，`weight_g` 保留，不清空条目。
  - 条目行：`weight_g > 0` 时在数量旁显示 `{g} g`（≥1000 g 显示 `{kg} kg` 一位小数），有 `bag_id` 时显示箱名小标签；编辑态（点文本进入的行内编辑）增加：`箱包` 下拉（未分箱 + 各箱包）、`单件重量(g)` 数字输入（0–50000，整数）。
  - 汇总规则：单箱重量 = `Σ(weight_g × qty)`（含已备与未备，页面脚注注明「按全部条目估算，含已备」）；总重 = 所有 packing 条目；`limit_g > 0` 且 单箱重量 > 限重 → 超限。显示只做提醒，不阻止保存/勾选。
- **对话**：`把当前行李清单存成「周末短途」模板` → `lists.edit(action="save_template", kind="packing", name="周末短途")`；`套用「周末短途」模板` → `lists.edit(action="apply_template", kind="packing", name="周末短途")`（按名字找当前用户该 kind 模板；同名取最新，找不到列出可用模板名）；回复只报新增/跳过项数。箱包与重量本轮仅页面编辑，不开放对话改。
- 模板与箱包不进入只读分享页与攻略文件。

#### 3.6.3 多币种与冻结汇率（B12，仅实际花费）

**范围声明（页面脚注 + 文档一致）**：行程预计、预算、`grand_total`、体检保持人民币口径不变；**只有「已记录」实际花费支持外币**，入账时折成人民币汇总；不支持切换旅行本位币、不做汇率收益/损失、不做历史汇率重算。

- **记一笔表单**：在金额前加 `币种` 下拉（默认 `CNY`）；选非 CNY 时展开一行 `1 {币种} = [____] CNY` 与 `取汇率` 小按钮 + 来源小字：
  - 切换币种 → 自动调 `GET /api/fx?currency=USD`；加载时输入框显示「取汇率…」；成功自动填入 `rate`，来源标 `Frankfurter · {at}`（`rate_source="frankfurter"`）。
  - 失败/超时 → 行内提示 `没取到汇率，请手动填写`（红色小字），不阻塞手填；手填合法汇率后 `rate_source="manual"`；不静默按 1 处理。
  - 提交校验：金额 > 0；外币必须有 `rate`（0 < rate ≤ 100000，最多 6 位小数否则四舍五入到 6 位）；CNY 强制 `rate=1, rate_source="fixed"`，不显示汇率栏。
  - 提交 body 的 `costs.items[]` 带 `currency, rate, rate_source, at`（见 §4.1）；顶部四卡/进度/分类对照用折合人民币，不跳动口径。
- **已记录列表**：
  - CNY 行保持 `¥68`；外币行显示 `$20.00 ≈ ¥142.40`，第二行小字 `汇率 7.12 · Frankfurter 12-16` 或 `汇率 7.12 · 手动`。
  - 编辑态：可改币种（重走取汇率/手填流程）、汇率（改后来源自动变 `manual`，用于纠正手填错误）、金额、分类、天、名称；**只改金额/文字时不动已冻结的汇率**；编辑后 `base_amount` 重算。
  - 删除、来自预订标记、按天小计与现有规则一致（小计均为 CNY）。
- **呈现与导出**：
  - 费用页脚注追加：`外币花费按入账时冻结的汇率折算成人民币汇总；之后汇率变动不改旧账；预计与预算仍为人民币。`
  - 有外币条目时「已记录」卡片下方加小字 `含外币折算`。
  - 费用 CSV 列改为：`日期, 天, 分类, 名称, 原币金额, 币种, 汇率, 折合人民币, 备注, 来源`；CNY 行 汇率=1、原币金额=折合人民币。
- **对话**：用户说「记一笔，晚饭 25 美元 / 买纪念品 300 港币」→ `costs.edit(action="add", currency="USD", amount=25, ...)`；工具内部调 `fx.rate_to_cny("USD")` 取汇率（或用户明确给了汇率则用用户的并标 `manual`）；取不到且用户没给 → 回一句让用户提供汇率，不猜；成功回复 `已记一笔：餐饮 $25.00 ≈ ¥178.00（按 7.12，Frankfurter）`。用户没说币种 → 按 CNY（不提汇率）。绝不把「折算」说成「已付款」。
- **降级**：无网络/汇率服务不可用 → 手填汇率仍可完整记账；整页不依赖外部服务；`/api/fx` 仅此一处调用。

### 3.7 共享交互约定

- **撤销**：`S.hist` 仍存整份 `S.plan` 快照（20 步），四页共用；Ctrl+Z / 顶栏「撤销」在所有页可用。撤销后按差异保存：`days / bookings / local_transport / travel` 有变 → 整份 `PATCH`；`costs` 或 `summary.budget` 有变 → `PATCH /costs`；`lists` 有变 → `PATCH /lists`；按顺序串行。
- **保存状态**：沿用 `#save-state` 文案（未保存 / 保存中… / 已保存 HH:MM / 保存失败）；费用、清单编辑同样显示。
- **反馈**：所有写操作成功给轻提示（toast 或胶囊上方状态）；失败保留本地状态并提示「保存失败：原因」，不清空用户输入。
- **主题**：新页面只用 `planner.css` 的 CSS 变量与既有组件类，明暗主题自动生效；不写死浅色。
- **可访问性**：页签 `role=tab`、`aria-selected`；自定义分段控件用 `aria-pressed`；表单 `label` 关联；键盘可完成记账与加清单项；`prefers-reduced-motion` 下关闭高亮动画。
- **口径诚实**：全站统一——估算标「估」、住宿价标「估算/实时」、城际票价标「你填的记录」、清单推荐标「推荐」、实际花费标「已记录（不代表已支付）」。

---

## 4 数据与接口设计

### 4.1 数据契约（除 `list_templates` 外全部存 `trips.plan_json`；不改 `trips` 表结构）

**`plan.costs`**（新增；B12 字段为扩展池，落地时启用）

```json
{
  "items": [
    {
      "id": "c1",
      "day": 2,
      "category": "餐饮",
      "title": "姜母鸭午饭",
      "amount": 68,
      "currency": "CNY",
      "rate": 1,
      "rate_source": "fixed",
      "rate_at": "",
      "note": "",
      "booking_id": "",
      "at": "2026-12-18 12:40"
    },
    {
      "id": "c2",
      "day": 1,
      "category": "交通",
      "title": "去程 高铁 G1651 泉州→厦门",
      "amount": 52,
      "currency": "CNY",
      "rate": 1,
      "rate_source": "fixed",
      "rate_at": "",
      "note": "",
      "booking_id": "in1",
      "at": "2026-12-16 21:40"
    },
    {
      "id": "c3",
      "day": 2,
      "category": "餐饮",
      "title": "晚饭",
      "amount": 25,
      "currency": "USD",
      "rate": 7.12,
      "rate_source": "frankfurter",
      "rate_at": "2026-12-16",
      "note": "",
      "booking_id": "",
      "at": "2026-12-18 19:10"
    }
  ]
}
```

- `id`：服务端归一化保证唯一（已有合法 id 保留；缺失/重复按 `c1, c2…` 补）。
- `day`：整数 `1..days_count` 或 `null`（未指定天）。
- `category`：`餐饮 | 住宿 | 交通 | 门票 | 购物 | 其他`；未知值归 `其他`。
- `title`：trim 后 ≤ 40 字，空则取 `category`；`note` ≤ 140 字。
- `amount`：**原币金额**，数字，`0 < amount ≤ 999999`，保留 2 位小数；`base_amount = round(amount * rate, 2)` 为折合人民币（不落库，由 `summarize` 计算并附在返回项上）；非法值归一化时丢弃该项（接口层新增/修改时直接 400，不静默吞）。
- `currency` / `rate` / `rate_source` / `rate_at`（B12 字段）：`currency` ∈ `CNY / USD / EUR / JPY / HKD / GBP / THB / SGD / KRW / MYR / AUD`，缺省 `CNY`；`rate` = 1 外币折合人民币（CNY 恒为 1）；`rate_source` ∈ `fixed（CNY）| frankfurter | manual`；`rate_at` 为取率日期 `YYYY-MM-DD` 或空。旧数据缺字段时归一化为 `CNY / 1 / fixed / ""`。外币缺合法 `rate`（非数字或 `≤0` 或 `>100000`）→ 归一化丢弃该条、接口层 400；`rate` 保留 6 位小数。**冻结**：保存后任何接口不再按最新汇率改已有条目的 `rate`；仅当用户显式编辑汇率时改为 `manual`。
- `booking_id`：可选，默认 `""`；关联城际预订的 `bookings[].id`。归一化时：plan 里不存在该 booking → 清空；同一 `booking_id` 只保留第一条（按排序后的第一条，其余清空 `booking_id` 但保留账目）；删除 booking 走同一规则自动解绑；前端据此显示「来自预订」与卡片「已记支出」。
- `at`：服务端本地时间 `YYYY-MM-DD HH:MM`，只读展示。
- 排序：读取时按 `day`（null 最后）、再按 `id` 数字稳定排序。

**`plan.lists`**（新增；B11 字段为扩展池，落地时启用）

```json
{
  "packing": [
    {"id": "p1", "text": "身份证", "cat": "证件", "qty": 1,
     "assignee": "", "done": false, "note": "", "auto": false,
     "bag_id": "", "weight_g": 0}
  ],
  "todo": [
    {"id": "t1", "text": "预订去程高铁：泉州 → 厦门", "cat": "预订", "qty": 1,
     "assignee": "", "done": false, "note": "", "auto": true}
  ],
  "bags": [
    {"id": "b1", "name": "登机箱", "limit_g": 7000, "color": "#c9762b"}
  ]
}
```

- `packing` 分类白名单：`证件 / 衣物 / 电子 / 洗护 / 药品 / 其他`；`todo`：`预订 / 证件 / 交通 / 住宿 / 行程 / 其他`；未知归 `其他`。
- `text`：trim 后 1–60 字，空丢弃、超长截断；同 kind 内重复（trim 后相等）合并保留第一条。
- `qty`：整数 `1..99`，默认 1；`done` / `auto` 布尔；`assignee` ≤ 20 字；`note` ≤ 140 字。
- `bag_id`（B11，仅 `packing` 有效）：默认 `""`（未分箱）；必须命中 `lists.bags[].id`，否则归一化清空；`todo` 忽略该字段。
- `weight_g`（B11，仅 `packing` 有效）：单件克重整数，`0..50000`，默认 `0`（0 = 未填，不估算）；重量贡献 = `weight_g × qty`；`todo` 忽略。
- `bags`（B11）：数组，默认 `[]`，上限 8 个；每项 `{id, name, limit_g, color}`；`id` 服务端唯一（`b1, b2…`）；`name` trim 后 1–20 字且不重名；`limit_g` 为 `0`（不限）或 `500..50000` 整数；`color` 从 6 个预设色值取，缺省第一个；删除箱包时同 plan 内所有条目 `bag_id` 清空。`tip`：旧数据/无 bags 时补 `[]` 与条目默认字段。
- 每类上限 100 条；`id` 服务端保证唯一（`p<n>` / `t<n>`）。
- 历史行程没有 `costs` / `lists` 时：**读接口与保存接口统一补规范空结构**（`{"items": []}` / `{"packing": [], "todo": [], "bags": []}`），不写迁移脚本。

**`plan.days[].attractions[].order_locked`**（B10，新增可选布尔）：缺省 `false`；`true` 表示顺路排序时该景点留在原顺序槽位；归一化只认布尔，其他值丢弃；不影响 `recalc` 与拖拽（用户仍可手动拖锁定项，拖拽后槽位以新顺序为准）。

**用户级模板表 `list_templates`**（B11，唯一新增表，`db._connect()` 里 `CREATE TABLE IF NOT EXISTS`）

```sql
CREATE TABLE IF NOT EXISTS list_templates (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL,
  name       TEXT NOT NULL,
  kind       TEXT NOT NULL,            -- 'packing' | 'todo'
  items_json TEXT NOT NULL,            -- [{text, cat, qty, weight_g, note}]
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_list_templates_user ON list_templates(user_id, kind, id);
```

- 同一 `user_id + kind + name` 视为同一模板（保存时覆盖 `items_json` 与 `updated_at`）；每用户模板数 ≤ 50；`name` 1–20 字；`kind` 仅 `packing|todo`；`items_json` 归一化规则同 `plan.lists` 条目，但只保留 `text / cat / qty / weight_g / note`（且仅 `packing` 保留 `weight_g`），不存 `done / auto / assignee / id / bag_id`，单模板 ≤ 100 条。
- 数据库函数（`db.py`）：`list_templates(user_id)`、`get_template(template_id, user_id)`、`save_template(user_id, name, kind, items)`（upsert，返回 `{id,...,updated:bool}`）、`delete_template(template_id, user_id)`（只按本人删）；全部带 `user_id` 条件，跨用户不可见/不可删/不可套用。

**`plan.summary` 派生字段**（由 `recalc.recompute` 与 `costs.summarize` 计算）

- `intercity_cost`：`Σ bookings.price`（`status != "cancelled"`，缺省 0）
- `grand_total`：`total_cost + intercity_cost`（均为人民币口径）
- `budget_ok`：`grand_total <= budget`（预算为空则无该字段）
- 实际花费汇总（`costs.summarize(plan).actual`）一律为人民币：`total = Σ round(amount × rate, 2)`，`by_category` / `by_day` 同口径；条目返回附 `base_amount`。
- 不变：`ticket_cost / hotel_cost / food_cost / transport_cost / total_cost / per_day` 语义保持；B12 不改预计与预算口径。

### 4.2 新增与修改文件

| 文件 | 动作 | 内容 | 负责人 |
|---|---|---|---|
| `mcp/tools/costs.py` | 新增 | `normalize(plan)`（`booking_id` 校验；B12 币种/汇率白名单与归一化、旧数据补 `CNY/1/fixed`）、`summarize(plan)`（实际汇总按 `round(amount×rate,2)` 折人民币，条目附 `base_amount`）、`add/update/delete/set_budget` 纯函数、`@register("costs.edit")` 工具入口（读 `edit_token` → 返回 `{plan, section:"costs", message}`，**不直接写库**） | 段翔晖 |
| `mcp/tools/lists.py` | 新增 | `normalize(plan)`（B11 补 `bags`、校验 `bag_id`/`weight_g`、模板字段归一化）、`suggest(plan, kind, opts)`（含场景 tags 规则）、`merge(plan, kind, items)`、`add/check/uncheck/remove/clear_done`、模板辅助 `snapshot_items(plan, kind)` / `apply_template_items(plan, kind, items)` / `weight_summary(plan)`、`@register("lists.edit")` 工具入口（返回包装，不直接写库） | 段翔晖 |
| `mcp/tools/transport.py` | 新增 | `apply(plan, action, payload)` 纯函数（set_mode / save_booking / delete_booking）、`@register("transport.edit")` 工具入口（内部调 `recalc.recompute` 后返回包装，不直接写库） | 段翔晖 |
| `mcp/tools/sortday.py` | 新增（B10 落地时） | 纯函数 `optimize_order(points, anchor=None)`（最近邻 + 2-opt，锚点固定首尾）、`sort_day(plan, day_idx)`（只重排未锁定景点槽位、阈值 0.2km、保留餐/备注/锁定项，返回 `{plan, changed, saved_km, before, after}`）；`@register("itinerary.sort_day")` 工具入口（读 `edit_token` → `recalc.recompute` → 返回整份 plan，与 `itinerary.revise` 同返回形态，映射到 `itinerary` 卡片） | 段翔晖 |
| `mcp/tools/fx.py` | 新增（B12 落地时） | `CURRENCIES` 白名单；`rate_to_cny(currency, timeout=…)` 调 `mcp/net.get_json(config.FX_URL, {"from": currency, "to": "CNY"})`，解析 `rates.CNY`、校验 >0、内存缓存 12h、`reset_cache()` 供单测；`FxError` 可读中文错误；不依赖第三方库 | 段翔晖 |
| `mcp/tools/recalc.py` | 修改 | 写入 `summary.intercity_cost / grand_total`；`budget_ok` 改按 `grand_total`；调用 `costs.normalize`、`lists.normalize` 保住新字段；不碰 `order_locked`、`costs`、`lists` 的扩展字段 | 段翔晖 |
| `mcp/tools/bookings.py` | 修改（小） | 必要时补一个 `intercity_total(plan)` 或保持 `SYNC` 清理；沿用 `ensure()` | 段翔晖 |
| `agent/health.py` | 修改（小） | `OVER_BUDGET` 用 `grand_total`（缺失回退 `total_cost`） | 段翔晖 |
| `db.py` | 修改（B11 落地时） | 建 `list_templates` 表 + 4 个函数（`list_templates/get_template/save_template/delete_template`，全带 `user_id` 过滤） | 段翔晖 |
| `config.py` | 修改（B12 落地时） | `FX_URL = os.environ.get("FX_URL", "https://api.frankfurter.app/latest")`、`FX_TIMEOUT = float(os.environ.get("FX_TIMEOUT", "4"))`、`FX_CACHE_TTL = int(os.environ.get("FX_CACHE_TTL", "43200"))` | 段翔晖 |
| `agent/pi_bridge.py` | 修改 | `_PRETTY` / `_CARD` 增补 3 个新工具（→ 卡片类型 `transport` / `costs` / `lists`）；B10 落地再补 `itinerary_sort_day`（pretty `itinerary.sort_day`，卡片 `itinerary`） | 段翔晖 |
| `agent/local_agent.py` | 修改 | `_CARDS`、`_summarize` 增补 3 个新工具；B10 落地补 `itinerary.sort_day` | 段翔晖 |
| `server.py` | 修改 | 新增 3 条基础路由（§4.3）；`_apply_trip` 支持 3 种新卡片；`_trip_digest` 增加交通/费用/清单摘要与工具指引；GET/PATCH 行程返回前归一化 costs/lists；扩展池落地时再加 `sort-day`、模板 4 条、`/api/fx` 与对应鉴权/错误处理 | 段翔晖 |
| `SYSTEM.md` | 修改 | 工具选择规则、诚实口径、一轮只改一页；B9 确认信息直填流程（先复述字段再确认）；扩展池落地时追加 B10 顺路排序 / B11 模板 / B12 外币记账规则 | 段翔晖 + 封超审文案 |
| `static/planner.html` | 修改 | 顶栏四页签；3 个 `<main class="page">` 容器；引入 `pages.css`、3 个页面脚本、`page-lists.css` | 王尉人 |
| `static/planner.js` | 修改 | 页签与 hash 路由；`renderAll` 按页调度；行程页交通只读化 + 跳转焦点；`ZX` 桥；`editSection` / section 保存 / 跨页撤销；占位文案；`ZX.openChatImport()`（B9 打开对话并聚焦）；B10 落地：天菜单「顺路排序」、行菜单「锁定顺序」、锁图标、`sortDay()` 调接口并入撤销栈 | 王尉人 |
| `static/planner.css` | 修改（小） | 顶栏页签样式、移动端两行顶栏、只读胶囊/链接态、`.zx-flash` 高亮；B10 锁定图标样式 | 王尉人 |
| `static/page-transport.js` | 新增 | 交通页渲染与事件；预订「记为实际支出 / 已记支出」状态（B7）；`从确认短信导入` 入口（B9） | 王尉人 |
| `static/page-costs.js` | 新增 | 费用页渲染与事件；来自预订标 + 跳转；`导出 CSV`（B8）；B12 落地：币种下拉、汇率输入/取汇率、来源标注、原币+折算展示、CSV 外币列 | 王尉人 |
| `static/page-lists.js` | 新增 | 清单页渲染与事件；导出（打印/Markdown/CSV）、隐藏已备、场景下拉（B8）；B11 落地：模板菜单（套用/另存/删除）、箱包概览与编辑、条目箱包/克重字段 | 封超 |
| `static/pages.css` | 新增 | 页面容器、页头摘要条、表格、卡片、响应式（不含清单专用样式）；B12 汇率行样式 | 王尉人 |
| `static/page-lists.css` | 新增 | 清单行、进度条、分类组样式、`@media print` 打印样式（B8）；B11 模板菜单、箱包 chip、超限态 | 封超 |
| `tests/test_costs.py` / `test_lists.py` / `test_transport.py` | 新增 | 离线单元测试（§5.1）；扩展池落地时扩充（B11 模板/箱包、B12 币种） | 谢毕护（段翔晖补用例） |
| `tests/test_sort.py` / `tests/test_fx.py` | 新增（B10 / B12 落地时） | 离线单元测试：排序算法与锚点/锁定/阈值；汇率解析/缓存/错误（mock `get_json`） | 谢毕护 |
| `tests/acceptance.py` | 修改 | 工具数断言 11 → 14（B10 落地再 → 15）；追加 AC-100 ~ AC-114（基础）；扩展池每落地一项追加对应 AC-115 ~ AC-119；保留原 102 项 | 谢毕护 |
| `tests/ui_check.js` | 新增 | 浏览器端回归脚本（控制台粘贴运行，检查页签/跳转/记账/清单/撤销） | 谢毕护 |
| `README.md` / `docs/需求规格说明书.md` / `docs/sprint-log.md` / `docs/BMPT-Beta冲刺计划.md` | 修改/新增 | 文档同步（§9.4） | 封超统稿，各人供段落 |
| `beta冲刺/` | 新增（仓库外工作目录） | 计划、博客、截图、发布稿 | 封超 |

### 4.3 HTTP 接口

**基础接口（承诺范围，新增 3 条；沿用 `_trip_route` 的权限校验：401 未登录 / 403 非本人 / 404 不存在）**

| 方法 | 路径 | 请求体 | 返回 | 说明 |
|---|---|---|---|---|
| PATCH | `/api/trips/{id}/costs` | `{"costs":{"items":[...]}, "budget": 1200}`（`budget` 可省略=不改，`null`=清空） | `{"ok":true,"plan":{...},"costs":{...汇总},"change":"..."}` | 归一化+校验；预算写回 `summary.budget` 并重算 `budget_ok`；**不调 `recalc.recompute`**，不改时刻/通勤 |
| PATCH | `/api/trips/{id}/lists` | `{"lists":{"packing":[...],"todo":[...],"bags":[...]}}` | `{"ok":true,"plan":{...},"lists":{统计},"change":"..."}` | 归一化+校验+去重+箱包校验；不重算 |
| POST | `/api/trips/{id}/lists/generate` | `{"kind":"packing\|todo\|both","tags":[],"travelers":[]}` | `{"ok":true,"plan":{...},"added":{"packing":n,"todo":m},"skipped":k,"message":"..."}` | 调 `lists.suggest` + `merge` 写回；不重算 |

**扩展池接口（仅对应功能开工并合入时注册路由；未落地时不存在这些路由，页面不调用）**

| 方法 | 路径 | 请求体 | 返回 | 说明 |
|---|---|---|---|---|
| POST | `/api/trips/{id}/sort-day`（B10） | `{"day": 2}` | `{"ok":true,"plan":{...},"changed":布尔,"saved_km":1.2,"before":["A","B"],"after":["B","A"],"message":"..."}` | 行程本人；`day` 必须为现有天序号，否则 400；`sortday.sort_day` → `recalc.recompute` → 有变化才落库并返回 `diff`；无变化不写库；`changed` 为 `false` 时 `plan` 为当前 plan |
| GET | `/api/list-templates?kind=packing`（B11） | — | `{"ok":true,"templates":[{"id":1,"name":"周末短途","kind":"packing","items":[...],"count":12,"updated_at":"..."}]}` | 登录即可；只返回当前用户模板；`kind` 可选过滤；按 `updated_at DESC, id DESC` |
| POST | `/api/trips/{id}/lists/templates`（B11） | `{"name":"周末短途","kind":"packing"}` | `{"ok":true,"template":{...},"updated":false,"plan":{...}?}` | 行程本人；从当前行程该 tab 快照条目（去 done/auto/assignee/id/bag_id）；同名同 kind 覆盖返回 `updated:true`；名字非法 400；上限 50 个 400 |
| DELETE | `/api/list-templates/{id}`（B11） | — | `{"ok":true,"id":1}` | 仅本人模板；他人模板按 404 处理（不泄露存在，避免枚举）；不存在 404 |
| POST | `/api/trips/{id}/lists/apply-template`（B11） | `{"template_id": 1}` | `{"ok":true,"plan":{...},"added":n,"skipped":m,"message":"..."}` | 行程本人且模板属于本人（否则 404/403）；合并去重；新条目 `done:false,auto:false,assignee:"",bag_id:""`；不重算 |
| GET | `/api/fx?currency=USD`（B12） | — | `{"ok":true,"base":"CNY","currency":"USD","rate":7.12,"source":"frankfurter","at":"2026-12-16"}` | 登录后可调；`CNY` 直接返回 `rate:1,source:"fixed"` 不联网；币种不在白名单 400；服务失败 502 `{"ok":false,"error":"汇率没取到：…可以手动填写汇率"}`（不返回猜测值） |

**通用约定**

- 校验错误返回 400 + 可读中文 `error`（如「金额必须是大于 0 的数字」「amount 超出上限」「外币需要有效汇率」「箱包名称不能为空」「模板不存在」）；请求体不是合法 JSON → 400。
- `GET /api/trips/{id}`、`PATCH /api/trips/{id}` 返回的 `plan` 必须含规范的 `costs` / `lists`（读时归一化不改库；写时归一化后落库）。B11 落地后 `lists.bags` 总存在（默认 `[]`），`packing` 条目总有 `bag_id:"" / weight_g:0`；B12 落地后 `costs` 条目总有 `currency/rate/rate_source/rate_at`。
- 现有 `POST /api/trips` 保持收 `plan` 原样 + 归一化新段；`/share/<token>` 与 `/api/trips/{id}/ics`、攻略生成不改。
- 不新增独立费用/清单列表接口；费用/清单随 `plan` 返回，前端只维护 `S.plan`。模板列表是唯一独立 GET（因跨行程、不属于单份 plan）。

### 4.4 MCP 工具（基础 11 → 14；B10 落地 → 15）

| 工具名 | 参数（`required` 必填） | 行为 | 卡片类型 |
|---|---|---|---|
| `transport.edit` | `edit_token`（必填）, `action`: `set_mode \| save_booking \| delete_booking`；`set_mode`: `scope`: `trip \| day \| leg \| hotel`，`mode`（可空串=恢复继承），`day`（day/leg/hotel 时必填），`to`（leg 时必填：到达景点名），`which`: `in \| out`（hotel 时必填：住处→首站 / 末站→住处）；`save_booking`: `booking_id`（有则改，无则加）+ booking 字段（`kind/mode/from/to/depart_date/depart/arrive/arrive_date/code/seat/price/status/day/travelers/note/segments/files/confirm/url`）；`delete_booking`: `booking_id` | 读 `edit_token` 对应行程 → 就地修改 → `recalc.recompute` → 返回 `{plan, section:"transport", message, messages?}` | `transport` |
| `costs.edit` | `edit_token`（必填）, `action`: `add \| update \| delete \| set_budget`；`add`: `amount`, `category`, `title`, `day`（可空）, `note`, `booking_id`（可空）, `currency`（B12，默认 CNY）, `rate`（B12，外币可选，不给则由工具取）；`update`: `id` + 可改字段（B12 可改 `currency/rate`）；`delete`: `id`；`set_budget`: `budget`（数字或 `null`） | 纯函数修改 + `costs.summarize`；**B12**：外币无 `rate` 时调 `fx.rate_to_cny(currency)`，失败抛可读 `ToolError`（请用户给汇率，不猜）；返回 `{plan, section:"costs", message}`，message 带「≈ ¥X（按 rate，来源）」 | `costs` |
| `lists.edit` | `edit_token`（必填）, `action`: `generate \| add \| check \| uncheck \| remove \| clear_done`；**B11 追加** `save_template \| apply_template`（`kind`: `packing \| todo`；`name` 或 `template_id`）；`kind`: `packing \| todo \| both`；`texts`（add/check/uncheck/remove 的文本数组，或 `text` 单个）；`ids`（可选，按 id）；`travelers` / `tags`（generate 用）；`items`（save_template 用，缺省取当前清单） | generate 走 `suggest` + `merge`；模板动作走 `snapshot_items` / `apply_template_items` + `db`（经 `edit_token` 拿 `user_id`）；其余纯函数修改；返回 `{plan, section:"lists", message, added?}` | `lists` |
| `itinerary.sort_day`（B10，落地后第 15 个工具） | `edit_token`（必填）, `day`（必填，天序号） | 读 `edit_token` 对应行程 → `sortday.sort_day` → 有变化才 `recalc.recompute`；返回整份更新后的 plan（与 `itinerary.revise` 同形态，`revise_note` 说明省了多少直线 km / 是否已顺路）；无变化原样返回并附说明 | `itinerary` |

- **所有工具一律不直接写库**：只通过 `edit_token` 读行程，返回更新后的整份 `plan`；持久化仍由 `server._apply_trip` 完成（与 `itinerary.revise` 同一路径，避免双写与两套权限）。B11 的模板保存/套用通过 `edit_token` 对应的 `trip.user_id` 操作 `list_templates`（模板表本身是用户级资源，工具内读写不涉及行程落库；行程内清单仍按「返回 plan → `_apply_trip`」落库）。
- 工具描述（description）写清：只改用户提到的那一项；金额必须来自用户原话、不能猜；无 `edit_token` 或令牌过期报错让用户重发；回复里说「已记录 / 已加入清单 / 已改为」，**绝不能说「已下单 / 已支付 / 已订票」**。B12：外币汇率要么来自工具返回值、要么来自用户原话，回复必须带「≈ ¥X」与汇率来源；取不到就问用户，不猜。
- `schemas` 继续走 `@register`，自动进 `/api/tools`、MCP `tools/list`、`/api/status.tools`。
- 同步修改：`tests/acceptance.py` 的 `FR-19` 工具数断言 11 → 14（B10 落地改 15）；README 工具表与「11 个工具」字样 → 14（或 15）；`/api/status` 的 `tools` 同步。

### 4.5 对话链路（有 Key 时）

```
用户说一句（带着 trip_id）
  → server: _load_trip + create_edit_scope → _trip_digest(plan, edit_token)
  → 模型看到摘要 + 工具表 → 调 transport.edit / costs.edit / lists.edit
  → 工具返回 {plan, section, message}
  → pi_bridge / local_agent 包成卡片 {type: "transport"|"costs"|"lists", data: {...}}
  → server._apply_trip：
       - 卡片类型为 itinerary：保持原逻辑（重算 + diff + 落库 + 生成攻略）
       - 卡片类型为 transport：取 data.plan（工具内已重算）直接归一化落库，不二次重算、不生成攻略
       - 卡片类型为 costs / lists：取 data.plan 仅归一化对应 section 后落库，不重算
       - result["trip"] = {id, plan, section, message, change, saved_at}（前端 applyTrip 用）
       - 一轮出现多个可写卡片时：优先 itinerary（既有路径），其余忽略并在 steps 留痕；
         SYSTEM.md 明确「一轮只改一个区域，改两处请分两轮」
  → 前端 applyTrip(t)：更新 S.plan、重绘所有页、当前页保持停留、状态栏显示 message
     （如「已记一笔：餐饮 ¥68」「已加入 6 项清单」「D2 已改为打车」）
```

- `_trip_digest` 追加示例（放在令牌说明之前）：

```
[交通] 市内默认 公交；D2 单独设了 打车；1 个单段覆盖；城际 2 段（去程 高铁 未订；返程 飞机 未订）
[费用] 预算 1200；预计 1042（含城际 612）；已记录 3 笔共 286 元（餐饮 168、交通 60、门票 58）
[清单] 行李 6/14（已备 5）；行前待办 1/5
可用 transport.edit / costs.edit / lists.edit 修改以上内容，均需传 edit_token。
```

- `SYSTEM.md` 增补硬规则：
  1. 用户说「记一笔 / 午饭 68 / 打车花了 42 / 门票 58」→ `costs.edit(action="add")`；金额取用户原话，没给金额先反问；记账不是付款。
  2. 用户说「某天改打车 / 都坐地铁 / 这段走路 / 回程改成高铁 / 加上去程 XXX」→ `transport.edit`；改整趟默认不许顺手改已单独指定的天；城际班次、价格没给就不填，不编车次。
  3. 用户说「列个行李清单 / 带什么 / 还要准备啥」→ `lists.edit(action="generate")`；用户提到同行人或场景（带爸妈、海边、爬山、商务）传 `travelers` / `tags`；回复只说新增了什么、依据（天气/天数/未订票），不超过 5 行。
  4. 回复里不许把记账说成付款、把清单说成已买、把交通记录说成已订票。
  5. 新建行程/改行程仍然用 `itinerary.*`；同一轮不要混用不同区域工具。
  6. **确认信息直填（B9）**：用户粘贴 12306 / 机票确认短信或邮件文字（或附件提取的文本）时，先在回复里列出「已识别：日期/车次/起讫/时刻/座位/票价；缺失：…」并问是否保存为城际段；用户确认后才调 `transport.edit(action="save_booking")`。只填原文出现的字段，缺失留空，不猜车次/价格；涉及住宿确认单则说明需在行程页「住宿」里手填；用户说「直接加」才可跳过确认一步到位；回复不得写「已购票/已付款」。
  7. **预订费用联动（B7）**：用户说「票已付 / 把去程记为实际支出 / 这笔交通费记一下」且能对应到某条 booking 时，调 `costs.edit(action="add", booking_id=…, category="交通", amount=…)`；金额以用户说的为准，用户没说就用 booking.price 并说明「按票价 ¥X 记」；同一 booking 已关联一笔则不重复建，告诉用户已记过；记账是记录，不说「已支付」。
  8. **顺路排序（B10，落地后启用）**：用户说「第二天太绕 / 帮我顺路排一下 / 优化一下顺序」→ `itinerary.sort_day(edit_token, day)`；只调一次；回复说清「按直线距离优化、时刻与通勤已重算、锁定的点没动」，不声称按实时路况；`changed:false` 就直说「顺序已经比较顺」。不知道哪天且没指代时先问哪一天。
  9. **模板（B11，落地后启用）**：用户说「存成模板 / 保存这份清单为模板」→ `lists.edit(action="save_template", kind, name)`（名字用用户原话，没给就问）；「套用 XX 模板」→ `lists.edit(action="apply_template", kind, name)`，找不到就列出可用模板名；回复只说新增/跳过多少项。
  10. **外币记账（B12，落地后启用）**：用户说「20 美元 / 300 港币 / 5000 日元」等 → `costs.edit(action="add", currency="USD", amount=20, …)`，不传 `rate` 让工具取；工具报错没取到汇率时问用户「1 USD 兑多少 CNY？」，绝不自己编汇率；成功回复必须含原币金额、汇率来源与约合人民币（如「$20 ≈ ¥142.40，按 7.12」）；没说币种一律 CNY；预算与预计仍按人民币，不要换算。
  11. 解锁/锁定的顺路排序、箱包与重量只做页面编辑，对话不主动改；用户问起时告诉他去哪一页操作。
- 无模型 Key：页面四页、费用记账、清单生成按钮、清单导出、费用 CSV、预订记支出全部可用；扩展池落地后的顺路排序按钮、模板套用/保存、箱包重量、汇率取数/手填与多币种记账也均可用；仅「对话跨页操作」与 B9 确认短信解析不可用（与现有无 Key 时对话降级口径一致，不另写第二套规则编排）。

### 4.6 兼容性约束（回归红线）

- 不改现有元素 id / data 属性 / 文案关键字：`panel-days`、`panel-places`、`map`、`pill-dock`、`panel-tab left/right`、`poi-cats`、`hover-card`、`btn-undo`、`save-state`、`days-body`、`cost-bar`、`data-act=health|compare|export|share`、`data-bk`（行程页不再用但保留样式类可）。AC-91 检查首页 HTML 含上述 8 个片段，必须继续通过。
- `recalc.recompute` 必须深拷贝并保留 `costs` / `lists` 等未知顶层键（现有实现已深拷贝，补 normalize 即可）。
- `plan.costs` / `plan.lists` 归一键只认白名单；未知字段丢弃，避免脏 JSON 进入 `plan_json`。
- 旧行程、只读分享、ICS、攻略文件、双方案对比、体检、会诊接口全部不受影响；`total_cost` 保持四拆合计。
- B10：`order_locked` 是条目可选布尔，旧数据缺省 `false`；`sort-day` 只改 `days[].attractions[].seq` 与顺序，不改其他字段；未传入 `order_locked` 的 `attractions` 经 `recalc` 重排后仍保留未知字段（`recalc` 深拷贝现有条目，不重建对象）。
- B11：`list_templates` 表用 `CREATE TABLE IF NOT EXISTS`，不碰已有表；所有模板读写带 `user_id` 条件，跨用户按 404/403 处理；`plan.lists` 新增 `bags` 后，旧前端读取忽略未知键不受影响；`delete bag` 只改 `plan`，不删条目。
- B12：旧 `costs.items` 缺币种字段一律归一化为 `CNY / rate=1 / fixed`，既有测试中 `amount` 语义与汇总数字不变；`summary.actual` 新增的折算只影响外币条目；预算/预计/体检数值完全不变；`config.FX_URL` 可用环境变量覆盖，测试不依赖公网。
- 不把任何密钥/数据库文件带入提交；`.env` 仍只在本地。

---

## 5 验收标准

### 5.1 自动化单元测试（关键模块，离线，标准库 `unittest`）

运行命令（仓库根目录）：

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

| 文件 | 覆盖模块 | 用例数 | 关键断言 |
|---|---|---|---|
| `tests/test_costs.py` | `mcp/tools/costs.py` | ≥12（B12 落地 ≥14） | 空/脏数据归一化；id 唯一；非法金额/分类处理；增改删；预算设置/清空；`summarize` 的预计（含城际非取消票价）、实际分类/按天、剩余与超支；`grand_total`；`set_budget` 后 `budget_ok`；`apply` 返回可读 `message`；**`booking_id` 合法保留 / 指向不存在预订被清空 / 同一预订只留一条关联 / 删除预订后账目保留**；**B12：旧数据补 `CNY/1/fixed`、外币缺汇率丢弃/400、`base_amount` 与汇总按 `round(amount×rate,2)`、冻结汇率不被后改、CNY 强制 rate=1、非法币种与超范围汇率** |
| `tests/test_lists.py` | `mcp/tools/lists.py` | ≥11（B11 落地 ≥13） | 归一化与去重；增/勾选/取消/删/清空已完成；基础清单包含证件/充电器/洗护；`rain_prob≥60` 生成雨具；低温/高温生成外套/遮阳帽；`爬山/海滨` 标签生成对应物品；**`商务` 标签生成电脑/正装**；未订 booking 生成待办、已确认不生成「预订」；无住宿生成「预订住宿」；重复生成不重复且保留 `done`；`auto` 标记与上限；**B11：`bags`/`bag_id`/`weight_g` 归一化、非法 `bag_id` 清空、`weight_g×qty` 汇总与超限、删箱包解绑保留条目、模板快照不含 done/auto/assignee/id/bag_id、套用模板去重且不覆盖已有项勾选态、`weight_summary` 纯函数** |
| `tests/test_transport.py` | `mcp/tools/transport.py` + `bookings.py` 纯函数 | ≥8 | `set_mode` 整趟不改当天覆盖；当天覆盖设置/清空继承；单段覆盖按到达点名设置/清空；酒店段覆盖；非法方式报错；booking 新增/改/删字段与状态校验；删除不存在 id 报错；`apply` 不直接写库（mock `db`）；经 `recalc` 的约束取末段时刻（用假数据避开网络） |
| `tests/test_sort.py`（B10 落地） | `mcp/tools/sortday.py` | ≥6 | 最近邻 + 2-opt 能解开交叉并缩短总长；有住处时首尾锚定（闭环从/回到住处）；锁定景点保持原槽位、未锁定按结果回填；三餐/备注顺序不变；<2 个可动点或无净收益（<0.2km）→ `changed:false` 不改 plan；非法 day 报错；不修改输入 plan（深拷贝） |
| `tests/test_fx.py`（B12 落地） | `mcp/tools/fx.py` | ≥5 | mock `get_json` 解析 `rates.CNY`；非法/缺失响应抛 `FxError`；缓存命中不重复请求、`reset_cache` 生效；CNY 直接返回 1/fixed 不请求；不支持币种报错；超时/网络错误转可读中文错误 |

- **基础承诺（B1–B7）≥ 31 个 unittest 用例**（上述前三文件）；**B10–B12 全落地时 ≥ 46 个**（再加 `test_sort` 与 `test_fx` 及扩项）。全部**不联网、不依赖模型 Key、不读写真实 `data/` 库**；需要 IO 的地方一律临时目录或 mock `db` / `get_json`。
- 每个文件顶部两行 docstring 说明被测模块；用例名中文或英文均可但断言信息要能一眼看懂失败原因（如 `self.assertEqual(s["actual"]["total"], 110, "两笔合计应为 110")`）。
- 截图：`python -m unittest discover ... -v` 全绿输出截一张（存 `beta冲刺/screenshots/06-unittest.png`），`python tests/acceptance.py` 全绿输出截一张（`07-acceptance.png`）。

### 5.2 HTTP 验收新增断言（`tests/acceptance.py`）

保留既有 102 项与运行方式；`FR-19` 工具数 11 → 14（B10 落地再 → 15）；**基础承诺 AC（必做）**：

| 编号 | 断言 | 数量 |
|---|---|---|
| AC-100 | 首页 HTML 含四个页签（`data-tab` 取 `plan` / `transport` / `costs` / `lists`）、三个新页面容器 id、引入三个页面脚本与 `pages.css`；原 AC-91 面板 id 仍在 | 3 |
| AC-101 | 费用：`PATCH /api/trips/{id}/costs` 新增一笔后 `GET` 回读金额/分类/天/名称一致 | 1 |
| AC-102 | 费用：负金额/非数字/超上限 → 400；未知分类归一化为「其他」；同名空 title 默认分类名 | 3 |
| AC-103 | 费用：`costs` 汇总正确（预计含城际、实际分类/按天、剩余）；改 `budget` 后 `budget_ok` 更新；清空预算后无 `budget_ok` | 3 |
| AC-104 | 费用：未登录 401 / 他人行程 403 / 不存在 404 | 3 |
| AC-105 | 费用：改一笔、删一笔后汇总同步；`costs.edit` 缺 `edit_token` 经 `/api/mcp` 调用返回 `isError` | 2 |
| AC-106 | 清单：`PATCH /api/trips/{id}/lists` 增加/勾选/删除后回读一致 | 1 |
| AC-107 | 清单：对一份含雨天（`rain_prob=80`）与未订`去程`/已确认`返程`的行程调 `lists/generate`：packing 含雨具；todo 含「预订…」且不含返程的预订项；`added` 计数与新增条数一致 | 3 |
| AC-108 | 清单：再次生成 `added` 为 0（或新增 0 条）且条目数不变；`done` 状态保留；清空已完成只删 `done` 项 | 2 |
| AC-109 | 清单：脏数据归一化（空文本丢弃、超长截断、未知分类归「其他」）；未登录 401 / 越权 403 | 3 |
| AC-110 | 工具：`GET /api/status` 的 `tools == 14`（B10 落地后为 15）；MCP `tools/list` 含 `transport.edit`、`costs.edit`、`lists.edit`（B10 落地加 `itinerary.sort_day`）；`transport.edit` 缺 token 报错 | 3 |
| AC-111 | 预算口径：`summary.grand_total == total_cost + 未取消城际票价`；预算恰好低于 `grand_total` 而高于 `total_cost` 时，体检命中 `OVER_BUDGET` | 2 |
| AC-112 | 兼容：整份 `PATCH /api/trips/{id}` 不会清空已有 `costs`/`lists`；无新字段的旧行程 `GET` 返回规范空结构（`costs.items` 为数组、`lists.packing/todo` 为数组） | 2 |
| AC-113 | 费用/清单接口不触碰行程时刻：调用前后 `days[*].attractions[*].arrival/time` 与 `summary.total_cost` 完全一致 | 1 |
| AC-114 | 预订 ↔ 费用（B7）：`PATCH /costs` 新增带 `booking_id` 的交通账目 → 回读保留关联、实际汇总含该笔；`booking_id` 不存在时被归一化清空；整份 `PATCH` 删除该 booking 后账目仍保留且 `booking_id` 为空 | 3 |

**扩展池 AC（仅落地该功能时写入并计入；未落地不写、不占承诺）**：

| 编号 | 对应 | 断言 | 数量 |
|---|---|---|---|
| AC-115 | B10 | `POST /sort-day` 对可改善的样例改变顺序并落库（`changed:true,saved_km>0`）；`order_locked:true` 的景点保持原槽位；同一行程再调 `changed:false` 且 plan 不变；未登录 401/越权 403/非法 day 400 | 5 |
| AC-116 | B11 模板 | `POST /lists/templates` 快照当前清单 → `GET /list-templates` 仅见本人模板且不含 done/auto/assignee/id/bag_id；`apply-template` 合并去重、已有条目勾选态不变；同名同 kind 再存 `updated:true` 且数量不翻倍；他人模板不可见/删除返回 404；非法名字 400 | 6 |
| AC-117 | B11 箱包 | `PATCH /lists` 带 `bags` 与条目 `bag_id/weight_g` 回读一致；非法 `bag_id` 清空、todo 条目忽略这些字段；删除箱包后条目保留且 `bag_id` 清空 | 3 |
| AC-118 | B12 费用 | 外币手动汇率入账后回读 `currency/rate/rate_source=manual`；`costs.actual.total == round(amount×rate,2)` 且分类/按天折算一致；外币缺汇率或汇率非法 → 400；CNY 忽略传入汇率强制 `rate=1,source=fixed` | 4 |
| AC-119 | B12 汇率/工具 | `/api/fx` 未登录 401；`?currency=CNY` 不联网返回 1/fixed；外币实时汇率取到则 `rate>0,source=frankfurter`，取不到标 SKIP 不 FAIL；B10 落地时 `tools==15` 且 `tools/list` 含 `itinerary.sort_day` | 4 |

合计：**基础承诺新增 35 个 `check`，目标 ≥ 137 项通过 / 0 失败**；扩展池每项按上表追加（B10 5、B11 9、B12 8；另有 AC-110 的工具数 14→15），**全落地时约 ≥ 159**。最终数字按实际落地项统计，博客与 README 不得把未落地项算入。

### 5.3 浏览器回归清单（`tests/ui_check.js` + 人工）

1. 顶栏四页签来回切换；刷新后停在当前页签；浏览器后退回到上一页。
2. 行程页：看不到任何交通编辑控件；点天头方式/胶囊/大交通卡/预算条 → 跳到对应页并高亮目标；住宿仍可编辑；地图正常 resize。
3. 交通页：改整趟默认不覆盖已覆盖的 D2；改 D2 当天覆盖；改单段 → 行程页胶囊变成实底且数值更新；改酒店段；booking 新增（去程/返程/城际）、编辑状态与多段、删除 → 行程页只读卡同步；约束（首日到达、末日截止）随 booking 所属天移动；非法时刻给提示不崩。
4. 费用页：记一笔（金额/分类/天/名称）→ 列表、已记录、进度条、分类对照即时更新；刷新后仍在；改预算 → 预计占比更新；编辑、删除；超支变警示色；未指定天分组；空态。
5. 清单页：两个 tab 切换；快速添加、行内改名、勾选、改负责人、删除、清空已完成；进度与分类计数更新；点「智能生成初稿」→ 出现「推荐」项与天气/待办依据提示；再点不重复；刷新后状态保留。
6. 撤销：费用页删一笔→撤销恢复；清单勾选→撤销；交通改方式→撤销；跨页撤销后各页一致（上限 20 步）。
7. 对话（有 Key）：费用页说「记一笔，午饭 68 元」→ 列表出现、状态栏提示；清单页说「帮我列一份 2 天行李清单」→ 新增推荐项；交通页说「第二天都打车」→ 当天覆盖生效；说「回程改成高铁」→ booking 更新；未给金额/地点时模型反问。
8. 无 Key 环境：四页功能、记账、清单生成按钮、手动保存全部可用；对话跨页操作不可用时有清楚降级提示。
9. 明暗主题、窄屏 375 / 768 / 1280 三档：页签可点、页面不横向溢出、胶囊不遮关键操作、表格可读。
10. 行程为空时四页：三个新页空态与「去排行程」按钮正常。
11. **B7 联动**：交通页给一条有票价的城际卡点「记为实际支出」→ 费用页出现对应一笔（带 `来自预订` 标、分类交通、金额=票价）→ 交通卡变「已记支出」，再点跳费用页并高亮；费用页删掉这笔 → 交通卡恢复按钮；交通页删预订 → 费用条目还在但不再标「来自预订」；连续点两次不重复建；票价 0 不显示按钮。
12. **B8 导出/隐藏**：清单页 `导出` 的 Markdown / CSV 下载文件内容正确（中文、转义、`[x]`/`已备` 对应当前勾选），浏览器打印预览只含当前清单；勾「隐藏已备」后已勾行消失、显示隐藏数、刷新仍记住；`场景` 选「商务」再生成出现电脑/正装类推荐；费用页 `导出 CSV` 用 Excel 打开中文不乱码且行数/金额一致。
13. **B9 确认短信**（有 Key）：交通页点「从确认短信导入」打开对话；粘入「12月20日 G1651 泉州08:12 厦门08:45 二等座 52元」→ 助手先复述字段并问确认 → 确认后城际卡出现且字段一致；只说「帮我加个去程」或信息缺一半时，缺失项留空/追问、不编车次与价格；粘贴住宿确认文字时助手说明去住宿表单手填。
14. **B10 顺路排序**（落地时）：D2 菜单点「顺路排序」→ 顺序变化、时刻与通勤重算、toast 报省了多少直线 km；再点一次提示已顺/无变化；锁定一个景点后重排，它留在原槽位；锁图标可见；排序后 Ctrl+Z 撤销恢复原顺序与时刻；<2 个点禁用/提示；对话「D2 太绕了帮我顺路排一下」等效；联网/断网都不影响（排序只用坐标）。
15. **B11 模板与箱包**（落地时）：清单页「把当前清单存为模板」→ 刷新/换一份行程后「模板」菜单仍能看到（同一账号）；套用后新增与去重提示正确、已有勾选项不被覆盖；同名再存提示已更新；删模板二次确认且列表消失；另一账号看不到/删不了；给条目设箱包与克重 → chip 显示 `已用/限重`、超限变红、总重与 `×qty` 正确；删箱包条目回「未分箱」且重量保留；`todo` tab 不显示箱包；对话「套用 XX 模板 / 存成模板」生效。
16. **B12 多币种**（落地时）：记一笔选 USD → 自动取汇率成功显示来源（Frankfurter）；断网/接口失败时提示手填并可用手填汇率入账（标「手动」）；$20 × 7.12 行显示 `$20.00 ≈ ¥142.40`、四卡/分类/按天均按 ¥142.40 计；之后改汇率/刷新不改已存账的 rate；编辑金额不改汇率、切币种重走取率；CNY 不显示汇率栏；CSV 中原币/币种/汇率/折合列正确；对话「记一笔晚饭 25 美元」回复带「≈ ¥178.00（按 7.12）」；预算与预计数字不变；`/api/fx` 失败不影响手填记账。
17. **未落地项检查**：扩展池中未完成的项，页面上**不出现入口/按钮/占位**，文档与博客写 backlog，验收数字不包含其 AC。

### 5.4 回归门禁

- 每次合入主干前：`python -m unittest discover -s tests -p "test_*.py"` 全绿 + `python tests/acceptance.py` 全绿（既有项不得变红）；作者之外的成员复核一次。
- 12-20 12:00 功能冻结后只允许修阻塞缺陷，且必须补/保对应断言。
- 发布前结论写进 README 与博客，使用实际数字（通过/失败/跳过），不得沿用旧数字。

---

## 6 冲刺排期（12-16 – 12-21，6 个日历日 / 5 个完整工作日）

> 每天按有效投入 3 小时/人估算；时间段为建议节奏，当日结束以里程碑为准。**扩展池（B8–B12）不占承诺排期**：只在里程碑提前达成且满足 §2.3 进入条件时插入，未完成整项回滚、不半接线。

| 日期 | 重点 | 并行工作 | 里程碑 |
|---|---|---|---|
| **12-16（三）** | 定稿与骨架 | 评审本计划并冻结契约；开 Issue 与分支；`costs.py` / `lists.py` / `transport.py` 空壳 + 测试骨架；`planner.html` 顶栏页签与路由骨架 + 空态；`ZX` 桥字段定稿；`tests/` 运行命令确认；扩展池契约（§4.1 字段/表/接口）随计划定稿，不写实现 | **M0（当晚）**：计划定稿（v1.2）；四页签可切换；模块/测试骨架提交；工具数断言改 14 |
| **12-17（四）** | 交通页 + 费用后端 | 王尉人：交通页完整（城际 + 市内三层 + 酒店段）与行程页只读化跳转；`ZX` 桥实现；城际卡 B7「记为实际支出 / 已记支出」按钮。段翔晖：`costs.py` 全套（含 `booking_id` 关联/归一化）+ `/costs` + `costs.edit` + `recalc` 汇总字段；`transport.py` 的 `save_booking` 字段描述补全（B9 依赖）。谢毕护：`test_transport.py`、`test_costs.py` 首版（含 AC-114 的关联用例）；AC-100/101~105 起草 | **M1（23:00）**：交通页可完成全部编辑并回写行程；`/costs` 接口可用；transport + costs 单测通过 |
| **12-18（五）** | 费用页 + 清单后端 | 王尉人：费用页 UI（四卡、对照表、快速记账、编辑删除、口径脚注、`来自预订` 标与跳转、导出 CSV）；`editSection` 保存与撤销。段翔晖：`lists.py`（normalize/suggest/merge/actions，含商务等场景 tags）+ `/lists`、`/lists/generate` + `lists.edit`。封超：清单页静态骨架与样式 + 生成文案 + 导出/隐藏已备结构。谢毕护：`test_lists.py`、AC-106~109 起草 | **M2（23:00）**：费用页端到端可用；清单两接口 + `suggest` 单测通过 |
| **12-19（六）** | 清单页 + 对话接通 + 扩展池评审 | 封超：清单页交互完成（两 tab、增改勾删、负责人、进度、生成按钮、隐藏已备、导出菜单与打印样式、场景下拉）。段翔晖：`transport.edit` 工具 + `_apply_trip` 三卡片 + `pi_bridge` / `local_agent` 映射 + `_trip_digest` + `SYSTEM.md`（含 B9 确认短信与 B7 记账规则）+ HTTP 返回归一化。王尉人：`applyTrip` 的 section 状态提示、跨页撤销、空态与移动端；交通页「从确认短信导入」入口。谢毕护：AC-110~114、`ui_check.js` 全流程脚本（含 B7/B8/B9 手测项） | **M3（18:00 砍单/扩展池评审；20:00 验收）**：四页全通；对话三操作本地实跑通过（有 Key 与无 Key 各一遍）；B7 联动可用。M3 全绿且有余力时，20:00 起按 §2.3 顺序启动扩展池第一项（B10 顺路排序） |
| **12-20（日）** | 扩展池窗口 + 冻结、回归、物料 | 08:00–12:00 仅作为扩展池窗口：**按 B10 → B12 → B11 → B9 → B8 顺序**，每项完成「后端 + 单测 + 对应 AC/浏览器检查」才合入；12:00 **硬冻结**，未完成项整项回滚分支（不留半成品/隐藏按钮）。12:00 后：谢毕护主导两轮全量回归（unittest + acceptance + 浏览器脚本）并记录；全员修阻塞缺陷；封超统稿 README / 需求规格 / SYSTEM / 冲刺日志；王尉人补截图与录屏；封超写博客初稿；全员过一遍发布脚本与现场体验流程；打 `v3.0.0-rc.1` | **M4（23:00）**：基础验收 ≥137 全绿（已落地扩展项另按其 AC 全绿）；文档与代码推送；博客初稿完成；演示彩排一次；未落地扩展项列入 backlog |
| **12-21（一）** | 定稿发布 | 上午最终回归与截图更新；博客定稿并提交；物料检查（离线基准行程、demo 账号、投屏、录屏备份）；发布会现场；打 tag `v3.0.0` | **M5**：博客提交；演示完成；仓库 v3.0.0 就绪 |

**发布前停机检查**：`v3.0.0` tag 指向干净提交；README 验收数字与实际一致；`docs/sprint-log.md` 含 12-16 至 12-21 每日记录；四人体会各 ≥100 字且署名本人；截图文件齐全；仓库无 `.env`、无 `data/*.db` 误提交。

---

## 7 角色与分工

按有效投入 3 小时/天折算人天，**合计约 24.3 人天**：其中基础（P0 + B7）约 19.7 人天，扩展池（B8–B12）约 4.6 人天。按 5 个完整工作日 × 4 人 × 3h ≈ 20 人天容量，全量超出容量；下表含「全部扩展池都落地」的上限估算，实际以 §2.3 砍单后的落地项为准。

| 成员 | 角色 | 承担模块 | 人天 | 占比 |
|---|---|---|---|---|
| **段翔晖** | 后端 / 工具层 | `costs.py`（含 `booking_id`、B12 币种/汇率）、`lists.py`（含场景 tags、B11 模板/箱包）、`transport.py`、`sortday.py`（B10）、`fx.py`（B12）、`db.py` 的 `list_templates` 表与函数、`config.py` FX 配置；`recalc` 汇总口径、`health` 预算规则、`bookings` 小改；`server.py` 基础 3 接口 + 扩展 6 接口、`_apply_trip`、GET/PATCH 归一化、`_trip_digest`；`pi_bridge` / `local_agent` 映射（含 `itinerary.sort_day`）；`SYSTEM.md` 规则 | 7.1 | 29.2% |
| **王尉人** | 前端 / 全栈 | 顶栏四页签与 hash 路由、`ZX` 桥、`editSection` 与跨页撤销、行程页交通只读化与跳转高亮、交通页（含 B7 记支出按钮、B9 导入入口）、费用页（含 B7 来源标、B8 费用 CSV、B12 币种/汇率/原币展示/CSV 列）、B10 天菜单顺路排序 + 行锁定 + 撤销、`pages.css`、移动端两行顶栏与明暗适配、`applyTrip` section 提示、截图与录屏 | 7.1 | 29.2% |
| **谢毕护** | 测试 / 部署 | `test_costs.py` / `test_lists.py` / `test_transport.py`（含 B11/B12 扩项）、`test_sort.py` / `test_fx.py`（落地时）；`acceptance.py` 扩基础 AC-100~114 与扩展 AC-115~119（仅落地项）；`ui_check.js`（含 B7/B8/B9/B10/B11/B12 手测项）；两轮回归与浏览器实测；无 Key/无网降级验证；部署/环境检查；验收截图 | 5.2 | 21.4% |
| **封超** | 产品 / 文档 / 清单页 | 清单页 `page-lists.js` + `page-lists.css` 与交互（含 B8 导出、打印样式、隐藏已备、场景下拉；B11 模板菜单、箱包概览与编辑、条目箱包/克重字段与超限样式）；清单生成规则文案、`推荐` 标注、空态/脚注口径；扩展池文案（排序口径/模板与箱包/多币种脚注）；博客统稿与提交；`docs/sprint-log.md` 维护；发布会脚本、体验任务卡、Q&A 预案；vlog 素材与剪辑 | 4.9 | 20.2% |

> 基础 19.7 人天已接近 20 人天容量；扩展池只能靠提前收口或压缩装饰/缓冲来挤，**不要用「都写进计划 = 都承诺做完」向老师或队友表述**。

**协作约定**

- 文件所有权：`planner.js` / `planner.html` / `planner.css` / `page-transport.js` / `page-costs.js` / `pages.css` 只由王尉人改；`page-lists.js` / `page-lists.css` 只由封超改；后端模块（含 `sortday.py`、`fx.py`、`db.py`、`config.py`）与 server 由段翔晖改；测试文件由谢毕护改（段翔晖可提 PR 式补丁）。跨文件需求先在群里说清 `ZX` 接口，由王尉人先合入桥再接页面。
- 每日 10 分钟站会：昨天卡在哪 / 今天做什么 / 需要谁拍板；超过 10 分钟没结论记 Issue 并默认采用推荐项。
- 每个功能先有验收断言（或单测）再合主干；进主干前非作者跑一遍验收。提交信息沿用 `feat: / fix: / style: / test: / docs:` 前缀。
- 提交仍由单一账号代推以减少冲突，贡献以冲刺日志与模块归属为准，博客中说明。

---

## 8 风险与预案

| 风险 | 预警信号 | 预案 |
|---|---|---|
| 6 天窗口不够 / 扩展池挤占核心 | 12-18 晚 M2 未达；或 M3 出现延期迹象 | 12-19 18:00 砍单/评审（§2.3）：P0+B7 优先，扩展池按 B8→B9→B11→B12→B10 反向砍；12-20 12:00 硬冻结，未完成整项回滚分支，不保留半接线入口 |
| 顺路排序打乱餐次/把点位移出/时刻变差 | 排序后某餐没了、`skipped` 增多或时刻离谱 | 只重排未锁定景点并填回原景点槽位，餐/备注槽位与住宿不动；排序只写 `seq`，时刻全交给既有 `recalc`；单测覆盖锁定/锚点/餐位不动；有 `skipped` 走现有提示并可撤销；无净收益不改 |
| 模板跨用户泄漏/重复 | 能看到或删掉别人的模板；同名存出多份 | SQL 全部带 `user_id`；他人模板按 404；同名同 kind upsert；AC-116 用两个账号互查；上限 50 个 |
| 汇率服务不可用/超时/限流 | 取汇率转圈或报错，记账被卡 | `/api/fx` 4s 超时 + 内存缓存 12h；页面失败立即展示手填并继续可提交；无 Key/无网仍能用手填汇率；验收取不到实时汇率标 SKIP 不 FAIL；绝不静默按 1 或埋死汇率 |
| 扩展池范围蔓延 | 同时开 B10/B11/B12 三条线，核心 bug 没人修 | 一次只开一项；进入条件硬约束；每项完成才开下一项；12-20 12:00 冻结后只修阻塞 |
| 改 `planner.js` 打坏既有 102 项 | 任何现有 AC 变红 | 不动受检 id/类名/接口；每次改动后跑 acceptance；只读化以「改渲染 + 改点击去向」为主，不重写 `renderDays` 结构 |
| 费用/清单误走整份 `PATCH` 触发重算（慢、挪时刻） | 记账后时刻变化 / 秒级卡顿 | 专用 section 接口；AC-113 断言前后时刻一致；撤销按差异选接口 |
| 新工具结果没落库 | 对话回复说改了但刷新丢失 | `_apply_trip` 显式分支 + 卡片类型映射 + 单元测试 mock 校验；本地用真实请求验三种操作并刷新页面确认 |
| 旧行程缺字段报错 | 打开旧行程 console 报错 | 读写两端 normalize；AC-112 用无新字段的旧 plan 验证；前端渲染对缺失字段做空值兜底 |
| 智能体夸大（把记账说成付款、把清单说成已买） | 回复出现「已支付 / 已预订」 | SYSTEM.md 硬规则 + 工具描述写入禁止项；页面文案统一「已记录 / 推荐 / 未订」；演示脚本提前固定口径 |
| 生成清单依据不可解释 / 重复项 | 重复点生成条目翻倍 | 纯函数 `suggest` + 去重 `merge`；单测覆盖雨/冷/热/标签/待办/重复；页面和对话都说明「依据 + 新增数」 |
| 外部依赖不可用（高德 / 模型 / 飞猪 / OSRM） | 现场断网或限流 | 页面四功能除「对话」外不依赖模型；预置离线示例行程；清单生成只用 plan 内已有天气与行程数据；录屏兜底 |
| 现场体验不可控 | 同学操作慢或用奇怪城市 | 准备两张任务卡（见 §9.3），预置 demo 账号与两份行程；任务限定在已排好的行程上改，不现场从零生成 |
| 多人改同一文件冲突 | merge conflict 反复 | 遵守文件所有权；新代码放独立页面文件；后端接口先定契约（本文 §4.1–4.4）再写实现 |

---

## 9 作业交付物与发布会

### 9.1 博客（题目：`BMPT-beta冲刺`，博客园）

| 必写章节 | 内容来源 | 主笔 / 素材 |
|---|---|---|
| 1. 项目概述与 Beta 目标 | 本文 §0–§1 | 封超 |
| 2. Alpha 遗留问题 + 探索思路和解决过程 | 从 §1.2 取 3 个重点：① 交通入口分散 → 独立交通页（含「回跳定位」做法）；② 预算只有估算 → 费用页口径统一（城际票价入 `grand_total`、预计 vs 实际）；③ 智能体只懂行程 → 三工具落库链路（为何不直接写库、`_apply_trip` 如何支持新卡片）；另如实列未解决项（会诊实录、公交估算、并发等） | 封超统稿；段翔晖/王尉人写技术细节；从 `sprint-log.md` 取真实卡点 |
| 3. 特色功能展示（截图/视频） | 四页 + 对话跨页操作 + 预订↔费用联动 + 清单导出/场景生成 + 确认短信直填；**扩展池落地的项再写**：顺路排序（锁定/省多少）、清单模板/箱包重量、多币种记账；每个功能一句「解决什么 → 怎么用 → 口径/诚实标注」；附一小节「参考 TREK 源码的取舍（§1.4，含哪些没落地）」 | 王尉人截图；封超文案 |
| 4. 自动化单元测试 | 基础三套（落地扩展项再加速度/汇率测试）覆盖点、如何离线运行（mock 网络）、与 acceptance 的分工；附两张终端截图 | 谢毕护 |
| 5. 团队协作与分工 | 角色表、每日站会/日志、Issue 与文件所有权、贡献比例说明 | 封超 |
| 6. 每位成员的体会和收获（≥100 字/人） | 必须本人写、写具体的事（哪次调试/哪个取舍），禁止 AI 代写套话 | 四人各自 |
| 7. 仓库与版本 | GitHub 链接、tag `v3.0.0`、验收实际数字、版本记录 | 封超 |

博客中的每张图都要有图注；数字（验收项数、单测用例数、工具数 14，B10 落地则 15）必须与最终运行结果一致；未落地扩展项明确写进「未完成 / 后续计划」，不得配「已实现」截图。

### 9.2 截图 / 录屏清单（存 `beta冲刺/screenshots/`）

| 文件 | 内容 |
|---|---|
| `01-topbar-plan.png` | 桌面 1280px：顶栏四页签激活「行程」+ 三面板 + 只读交通胶囊 |
| `02-transport.png` | 交通页：城际两段（含状态/多段）+ 市内三层与路段表（含「估/路线」） |
| `03-costs.png` | 费用页：四卡、进度、分类对照、已记录列表（含一条编辑态） |
| `04-lists.png` | 清单页：行李清单（推荐标、负责人、进度）+ 待办 tab |
| `05-chat-cross-page.png` | 费用页/清单页上对话一句后新增结果 + 状态栏提示（前后对比拼图或连续两张） |
| `06-unittest.png` | `python -m unittest discover ... -v` 全绿输出 |
| `07-acceptance.png` | `python tests/acceptance.py` 全绿输出（含工具数 14 与新增 AC） |
| `08-mobile.png` | 375px 窄屏：两行顶栏 + 清单/费用页 |
| `09-dark.png` | 暗色主题下的费用页或清单页 |
| `10-booking-expense.png` | 交通页城际卡「记为实际支出 / 已记支出」+ 费用页「来自预订」条目 + 跳转高亮 |
| `11-lists-export.png` | 清单页场景下拉、导出菜单与打印预览（或下载后的 Markdown/CSV 内容） |
| `12-confirm-import.png` | （有 Key 时）粘贴确认短信 → 复述字段 → 确认后城际段出现 |
| `13-sort-day.png`（B10 落地时） | 行程页天菜单「顺路排序」/ 行锁定图标 / 排序前后顺序与 toast（省了多少 km） |
| `14-templates-bags.png`（B11 落地时） | 清单页「模板」菜单（套用/另存/删除）+ 箱包概览 chip（含一个超限）+ 条目重量/箱包编辑 |
| `15-multicurrency.png`（B12 落地时） | 费用页记账表单币种/汇率行 + `$20 ≈ ¥142.40` 行 + 费用 CSV 外币列 |
| `demo-30s.mp4`（可选兜底） | 30–60 秒录屏：切四页 → 记账 → 生成清单 → 一句话跨页操作 |

### 9.3 发布会（Sale 软件）

**总体使用流程（一句话串起来）**

「说一句 → 行程排出来并可拖改 → 到交通页把城际和市内三层定下来 → 费用页看预算、旅途中随手记账 → 清单页生成并勾掉行前准备 → 全程随时对智行说一句来改。」

**6–7 分钟脚本**

| 时间 | 内容 | 画面 / 动作 |
|---|---|---|
| 0:00–0:40 | 痛点：一次旅行的计划散在四处（地图收藏、聊天记录、记账 App、备忘录）；Trek 把它们收进一个工具，我们更进一步——收进一个**听得懂话**的工作台 | 一页对比图 |
| 0:40–2:00 | 总体流程 live：预置「泉州 2 天」行程；切到交通页看城际 + 市内三层；切费用页看预算四拆；切清单页点生成 | 浏览器实机 |
| 2:00–3:40 | **杀手级功能**：费用页对胶囊说「记一笔，午饭 68 元」→ 记录出现；清单页说「帮我列一份 2 天行李清单」→ 推荐项按天气出现；交通页说「第二天都打车」→ 当天覆盖生效并标「本天」；点「撤销」再演示可逆 | 实机 + 状态栏提示 |
| 3:40–4:40 | **收尾闭环（B7/B8/B9）**：交通页去程卡点「记为实际支出」→ 费用页多一笔并带「来自预订」；清单页选「商务」再生成并导出 Markdown/打印；粘一段 12306 短信先复述再确认成城际段 | 实机切页 |
| 4:40–5:30 | **扩展池（若落地才讲，未落地不讲）**：D2 一键顺路排序（锁定一个点、展示省了多少直线 km、撤销）；清单存为模板再套用 + 箱包超限；记一笔 25 美元自动折人民币并显示冻结汇率。之后讲诚实口径：三层继承、估/路线/你填的记录/实际的区分、改动当场落库 | 实机切页；未落地直接跳过并留到 Q&A |
| 5:30–6:10 | 工程可信：基础 3 套（+扩展项）离线单测 + 验收（基础 ≥137，扩展项按落地追加）全绿 + 零第三方依赖 `python server.py` 即跑 | 终端 |
| 6:10–6:50 | 未来方向：公交/地铁真实班次、PWA 离线、协作与分账、收据 OCR、路网距离矩阵版顺路排序、会诊实录迁移、CI | 路线图一页 |
| 6:50–7:20 | 现场抽两位同学体验 + Q&A | 见下 |

**现场体验任务卡（抽同学）**

- 任务 A（费用 + 清单 + 联动，无需模型 Key 也可完成）：「在这份泉州行程里记一笔 120 元的住宿定金；再点一下生成行前待办，把『预订住宿』勾掉；最后到交通页给去程点『记为实际支出』。」
- 任务 B（交通 + 撤销，若模型可用）：在胶囊里说「第二天都打车」，再到交通页看一下 D2 当天方式；然后撤销一步。
- 任务 C（可选，若有 Key）：「把这段 12306 短信变成城际段」——助手先复述字段，同学点确认；答不上来切回任务 A。
- 兜底：若模型不可用/网络抖动，改由「页面按钮 + 输入框」完成任务 A；或改用本地录屏演示，不现场排查。
- 预置：demo 账号（`demo / demo1234`）、一份完整行程、浏览器缩放到 125% 便于投屏；断网预案（本地起服务，清单生成只用 plan 内数据）。

**Q&A 预案**

| 可能提问 | 回答要点 |
|---|---|
| 和 Trek 有什么区别？ | TREK 是功能齐全的协作型旅行规划器；我们按它的页面分工取了四页（见 §1.4 实际源码核对），把「行程 / 交通 / 费用 / 清单」拆开，并让智能体成为统一入口——能改、能记账、能生成清单，改动可撤销、可解释；体量上我们是课程项目，不吹功能数量，也不照搬多用户/分账 |
| 参考了 TREK 哪些设计，哪些没抄？ | 抄了（按落地项如实说）：Transports 独立成页、Lists 双清单与打印/导出、Costs 的分类对照/按天/CSV、预订关联费用、确认信息导入前先复核；扩展池落地项：顺路排序（最近邻 + 2-opt，简化成直线距离）、清单模板/箱包重量、外币冻结汇率（Frankfurter）。没抄：WebSocket 协作、权限矩阵、插件、多人分账/结算、收据 OCR、EML/PDF 解析、Tours |
| 这些数据是真的吗？ | 景点/路线/天气沿用真实接口并保留来源与时刻；住宿价、公交/地铁用时是估算并标「估」；城际票价与实际花费是用户填写/自报，界面明确写「记录，不代表已支付」 |
| 为什么要拆成四页，单页不好吗？ | 交通三层继承、费用对照、清单分组信息量都大，塞回单页会回到「找不到入口」；拆页后每页一个任务，顶栏一眼知道去哪 |
| 智能体会乱改吗？ | 改动只通过 `edit_token` 作用于当前行程；一轮只改一个区域；每步进撤销栈（20 步）；摘要里能看到当前状态，模型不能碰别的行程 |
| 为什么不用 pytest / FastAPI / 前端框架？ | 作业与机房环境要求零依赖可跑；标准库 unittest + HTTP 验收 + 原生 JS 是明确取舍，功能不受限 |
| 测试怎么保证不是「自说自话」？ | 单元测试离线测纯函数；验收脚本对真实运行服务发请求并查库回读；失败不静默，环境缺失标 SKIP 且单独说明 |
| 哪些没做？ | 会诊实录页内展示未迁移、公交地铁仍估算、多人协作/分账/收据 OCR 未做、EML/PDF 确认单解析未做（只做文本粘贴）、单机 SQLite 无并发压测；**扩展池（B8–B12）按 12-20 冻结时的实际落地清单说，未落地的挨个点名进 backlog**；都写在 README 局限与博客里 |
| 分工怎么证明？ | 冲刺日志每日记录、Issue 与文件所有权、每人模块与提交记录；统一账号代推的原因写在博客 |

### 9.4 仓库与文档更新清单（`v3.0.0` 前完成）

- [ ] 代码全部合入 `main`，打 tag `v3.0.0` 并推送 `https://github.com/zayuchips/zhixing-travel-agent`
- [ ] `README.md`：新增 §4.14「Beta 冲刺：四页工作台」；API 表加基础 3 条（扩展项落地再按实际追加 6 条，未落地不写）；MCP 工具表/数量 11 → 14（B10 落地为 15）；验收数字按实际（基础 ≥137 + 已落地扩展项 AC）；版本记录加 `v3.0.0`；目录结构加新文件
- [ ] `SYSTEM.md`：工具规则与诚实口径（与 §4.5 一致，扩展规则只在对应功能落地后写入）
- [ ] `docs/需求规格说明书.md`：补 Beta 功能需求（B1–B7 承诺项 + 实际落地的 B8–B12）、接口表、数据字典（含 `list_templates` 表、`plan.costs/lists` 扩展字段、`order_locked`）；更新工具清单
- [ ] README 新增「参考 TREK 源码的取舍」小节（§1.4 摘要，注明对照的是本机 TREK 仓库的哪些文件/功能），并列出扩展池实际落地与未落地清单，避免把未实现的功能写成已实现
- [ ] `docs/BMPT-Beta冲刺计划.md`（本文件副本）；`docs/sprint-log.md`（每日日志）；`docs/screenshots/` 或博客引用 `beta冲刺/screenshots/`
- [ ] 不提交 `.env`、`data/*.db`、日志、个人临时文件；检查 `.gitignore`
- [ ] 博客发布并提交到课程平台；作业要求链接与仓库链接核对无误

---

## 10 日常记录模板

### 10.1 每日冲刺日志（`docs/sprint-log.md`，一人一行）

```markdown
## 2026-12-17
- 段翔晖：完成 costs.py 的 normalize/summarize 与 /costs 接口；卡在预算字段旧行程缺失时的回退，改为 total_cost 兜底。
- 王尉人：交通页城际卡片与只读跳转完成；发现去掉 modeBar 后键盘聚焦丢了一位，已修。
- 谢毕护：test_costs.py 12 个用例过；起草 AC-101~105。
- 封超：清单页骨架与空态文案；整理发布会痛点页。
站会决策：费用页「未指定天」默认不猜天（避免记错账）；验收目标按实际数字记录。
```

### 10.2 博客「探索思路和解决过程」素材模板（遇到卡点当日记一行）

```markdown
### 问题：<一句话现象>
- 表现 / 证据：<报错、复现步骤、截图或断言名>
- 先试了什么：<方案 A，为什么不行>
- 再试了什么：<方案 B，为什么行>
- 最终做法：<改了什么文件/接口；断言或单测如何保证不再犯>
- 留下什么：<未解决部分 / backlog 条目>
```

### 10.3 成员体会要求

- 每人 ≥100 字，写自己在 Beta 里真实遇到的一个问题和取舍；建议结构：我原本以为 → 实际卡在哪 → 怎么改 → 现在怎么看。
- 由本人提交，统稿人只修错别字；不得使用统一模板句。

---

*本计划为 Beta 冲刺唯一执行口径；开发中若范围、接口或数据契约需要变更，在 `docs/sprint-log.md` 记录「原计划 → 变更 → 原因 → 影响」，并同步更新本文件版本号与 §2.3 砍单记录。*
