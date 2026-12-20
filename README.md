# 智行 · 出行规划智能体

> **你说一句，我做一路。**
> 广东工业大学 计算机学院 · 计科 24 级 78 班 · 软件工程团队 **BMPT**

用户用自然语言说需求，智能体自己决定查什么、按什么顺序查，调用真实接口拿数据，排出一条**能照着走的时间轴**：每一站有到达 / 离开时刻、上一站过来的通勤分钟数；闭馆、到那儿已关门、要等太久的点会被跳过并写清原因；排不下的时段就留白，不硬塞。

到了 v3.1.0，「一条时间轴」长成了**一份行程、四页联动的工作台**：

- **行程**：查看与调整时间轴（拖拽换序、跨天、锁定、顺路排序、体检、方案对比、导出、分享）
- **交通**：城际 booking + 市内三层方式 + 每段真实地点的路线明细（高德线路 / 换乘 / 票价 / 用时）
- **费用**：预算、预计、实际三本账 + 分类对照 + 按天小计 + 多币种冻结汇率
- **清单**：行李清单 / 行前待办 + 模板 + 箱包限重 + 打印 / Markdown / CSV 导出

智能体能跨页操作：在费用页说「记一笔，午饭 68 元」、在清单页说「帮我列一份 2 天行李清单」、在交通页说「第二天都打车」，改动当场落库、可撤销、说得清依据。

---

## 立即体验（v3.1.0）

| 方式 | 入口 | 说明 |
|---|---|---|
| **在线预览** | https://zhixing-travel-54058.app.workbuddy.host/?sharecode=CBWLPIWJTA | WorkBuddy 托管，免安装；演示账号 `demo / demo1234` 预置完整的成都 5 天与泉州 2 天示例（含预订、22 / 11 笔记账、清单与箱包、3 个模板）。**不携带任何 Key**：在「设置」填自己的模型 / 高德 / 飞猪 Key 后解锁对话与实时数据；四页工作台、记账、模板导出、顺路排序与降级对话不填也能用 |
| **Windows 免安装版** | [Releases · v3.1.0](https://github.com/zayuchips/zhixing-travel-agent/releases/tag/v3.1.0) → `Zhixing-Windows-x64.zip`（约 44 MB，附 `.sha256`） | 解压双击 `Zhixing.exe`；内置 Python 运行时 + Node 22 + flyai CLI，目标机不用装 Python / Node / flyai；数据写 exe 同级 `data/` 与 `.env`；首次启动导入示例行程 |
| **源码运行** | `python server.py` | 只用 Python 3 标准库，零第三方依赖；默认 `http://127.0.0.1:8000` |

> 分发渠道：exe 作为 **GitHub Releases 附件**发布（`dist/`、`build/`、`vendor/` 已在 `.gitignore`，仓库不存二进制）。GitHub Packages 是 npm / Maven / NuGet / Docker 等包仓库，不用于分发 exe。

![登录页：左右分栏 + 点阵世界 + 登录表单](docs/screenshots/v3/login.png)

---

## 目录

1. [项目概览](#1-项目概览)
2. [快速开始](#2-快速开始)
3. [配置与 Key](#3-配置与-key)
4. [功能详解](#4-功能详解)
5. [架构与数据](#5-架构与数据)
6. [API 与工具](#6-api-与工具)
7. [测试与验收](#7-测试与验收)
8. [部署与分发](#8-部署与分发)
9. [项目结构](#9-项目结构)
10. [已知局限](#10-已知局限)
11. [文档与版本记录](#11-文档与版本记录)
12. [团队与声明](#12-团队与声明)

---

## 1. 项目概览

### 1.1 它解决什么问题

一次旅行的计划通常散在四个地方：地图收藏、聊天记录、记账 App、备忘录。智行把它们收进一个**听得懂话**的工作台：

| 痛点 | 做法 |
|---|---|
| 改交通要分清整趟 / 当天 / 单段 / 酒店段，找不到在哪儿改 | 交通页作唯一编辑入口；行程页交通只读，点胶囊直接跳到对应路段并高亮 |
| 只有「预计花费」，实际花了多少没处记 | 费用页三本账：预算、预计（含城际）、实际记录；分类对照 + 按天小计 |
| 排完就结束，出发前带什么、还要订什么没人管 | 清单页：行李 / 待办双清单、模板、箱包限重、导出 |
| 智能体只会改行程 | 4 个跨页工具（`transport.edit` / `costs.edit` / `lists.edit` / `itinerary.sort_day`），一句话改一处、可撤销 |
| 交通页只有「起点 → 终点」，没有真线路 | 路段落到真实地点（哪家酒店 → 哪家餐厅）；接高德公交 / 步行 / 驾车明细，失败退回估算并标「估」 |

### 1.2 数据口径（固定约定）

| 数据 | 来源 | 界面标注 |
|---|---|---|
| 天气 | open-meteo 预报（最多 16 天） | 附来源与取数时刻 |
| 城际里程 / 耗时 | OSRM 真实路网（只接受城市级地名） | 标明真实路网 |
| 景点 / 餐厅 / 酒店 POI | 高德 Web 服务；无 Key 回退 `data/cities.json` 9 城示例 | `source=amap / local` |
| 市内步行 / 打车 / 自驾 | 优先高德明细，其次 OSRM 路网 / 平均速度估算 | 路线 / 估 |
| 公交 / 地铁线路 | 高德公交一体化（`amap_legs.enrich`） | 高德公交；拿不到则估算并标「估」 |
| 酒店房价 | 默认按档位估算；点「飞猪实时价」走 FlyAI 真实报价（需 Key） | 估算 / 飞猪实时价 |
| 门票 | 高德 `biz_ext.cost`（多数为空，不编造） | 缺失就写缺失 |
| 实际花费 | 用户自报记录 | 明确「记录不代表已支付」；多币种入账冻结汇率 |
| 汇率 | Frankfurter（缓存 12h）；取不到要求手填 | 标注来源与日期 |

**三条底线**：拿不到就说拿不到，不填假数字；估算必须标「估」；记账只是记录，不等同付款 / 已下单。

### 1.3 当前状态（2026-12-20）

| 项 | 数值 |
|---|---|
| 版本 | v3.1.0（Tag `v3.1.0`，GitHub Release 已发布） |
| 后端 | `server.py` 单进程 HTTP 服务，Python 3 标准库 + SQLite，零第三方依赖 |
| 前端 | 原生 JS + CSS 四页工作台，hash 路由，无构建步骤 |
| MCP 工具 | 15 个（含 4 个跨页工具） |
| 单元测试 | 6 个文件 113 例全过（离线、mock 网络与数据库） |
| HTTP 验收 | 159 项：158 通过 / 0 失败 / 1 跳过（AC-11 依赖雨天天气条件，本次预报窗口未触发） |
| 浏览器回归 | `tests/ui_check.js` 13/13（真实 DOM 操作后自动恢复行程） |

---

## 2. 快速开始

**前置**：Python 3.10+（开发与验证环境 Python 3.13）。不需要 `pip install` 任何包，不需要 Node。

```bash
git clone https://github.com/zayuchips/zhixing-travel-agent.git
cd zhixing-travel-agent
python server.py
```

打开 http://127.0.0.1:8000 ，自动创建体验账号 `demo / demo1234`。

**不配任何 Key 也能做的事**：四页工作台、示例城市（广州 / 长沙 / 北京 / 上海 / 成都 / 西安 / 杭州 / 重庆 / 深圳）POI 与规则排程、拖拽 / 跨天 / 顺路排序、记账与多币种手填汇率、清单与模板 / 箱包、导出 HTML / Word / `.ics` / 分享链接、规则降级对话。

**配 Key 后解锁**：模型对话与跨页工具、高德全国 POI 与市内线路明细、飞猪实时房价。

想要 `.env` 模板：`cp .env.example .env` 按需填写（Key 也可以只在应用设置页填，见 §3）。

跑测试：

```bash
python -m unittest discover -s tests -p "test_*.py" -v
python tests/acceptance.py        # 需先启动服务
# 浏览器回归：登录后把 tests/ui_check.js 粘贴进控制台，或注入执行
```

---

## 3. 配置与 Key

### 3.1 两层配置

1. **部署默认**：`.env`（启动时自动加载）或环境变量，提供端口、数据库路径、模型接口、服务端公共 Key 等默认值。`.env` 已在 `.gitignore`，不入库。
2. **用户自己的 Key（设置页）**：登录后 →「设置」填模型 / 高德 / 飞猪 Key 与模型名。Key **按账号保存在 SQLite `user_settings`**（不写服务器 `.env`），请求线程只用自己的 Key 覆盖默认；其他账号读不到也用不到，界面只脱敏回显（如 `7fce****4954`）。标题 / 记忆抽取后台线程继承同一份快照；模型 401/403 冷却也按「接口 + Key + 模型」分组，不连累别人。

> 线上预览 `.env` 不含任何 Key；谁想用模型 / 高德功能，就注册自己的账号并填自己的 Key。

### 3.2 Key 从哪来

| Key | 用途 | 获取入口 |
|---|---|---|
| 模型 API Key | 对话、跨页工具、体检建议、会诊 | [阿里云百炼](https://bailian.console.aliyun.com/)（OpenAI 兼容端点 `https://dashscope.aliyuncs.com/compatible-mode/v1`）或任意兼容端点（改 `LLM_BASE_URL`） |
| `AMAP_KEY` | 高德 POI / 线路明细（须申请 **Web 服务** 类型） | [高德开放平台控制台](https://console.amap.com/dev/key/app) |
| `FLYAI_API_KEY` | 飞猪实时房价（`hotel.quote`） | FlyAI 控制台；FlyAI CLI 或桌面版内置运行时会读取该环境变量 |

### 3.3 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `PORT` | `8000` | HTTP 端口 |
| `BIND` | 未设 `PORT` 时 `127.0.0.1`；设了 `PORT` 时 `0.0.0.0` | 监听地址；托管平台注入 `PORT` 时自动绑 `0.0.0.0`；本机仍只绑回环 |
| `DB_PATH` | `data/zhixing.db` | SQLite 文件位置 |
| `ZX_DATA_DIR` | 应用同目录 `data/` | 数据目录（桌面版可改到别处） |
| `LLM_API_KEY` / `DASHSCOPE_API_KEY` | 空 | 模型 Key；`LLM_API_KEY` 优先 |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI 兼容端点；`.env.example` 预填阿里云百炼地址 |
| `LLM_MODEL` | `deepseek-chat` | 轻量模型调用（记忆抽取、标题、会诊） |
| `LLM_TIMEOUT` | `25` | 轻量模型调用超时（秒） |
| `AMAP_KEY` | 空 | 高德 Web 服务 Key |
| `FLYAI_API_KEY` | 空 | 飞猪 API Key |
| `FX_URL` / `FX_TIMEOUT` / `FX_CACHE_TTL` | Frankfurter / `4` / `43200` | 汇率来源、超时、缓存秒数 |
| `AMAP_LEG_TTL` | `604800` | 市内线路明细缓存秒数（7 天） |
| `DISABLE_SIGNUP` | `0` | 设 `1` 关闭注册 |
| `DEMO_PASSWORD` | `demo1234` | 体验账号密码 |
| `AGENT_ENGINE` | `local` | `local` = 自研工具循环（默认）；`pi` = 可选 Pi 引擎（需 Node + Pi CLI） |
| `PI_BIN` / `PI_PROVIDER` / `PI_MODEL` / `PI_SYSTEM_PROMPT` / `PI_TIMEOUT` / `PI_MAX_SESSIONS` | — | 仅 Pi 引擎使用 |
| `HTTP_TIMEOUT` / `OSRM_URL` | `12` / OSRM 演示服 | 外部路网请求 |
| `ALLOW_OFFLINE_FALLBACK` | `1` | 外网失败时允许回退离线示例数据 |

`.env.example` 还包含 `TUNNEL_TOKEN`（Cloudflare Tunnel 部署用，可选）。

---

## 4. 功能详解

### 4.1 登录、主题与移动端

- **登录页**：左右分栏——左侧 canvas 点阵世界与 `Your Trips , Your Plan.`，右侧登录 / 注册表单（记住我、密码显示切换、「试用演示」一键登录）。登录成功后播放一段「起飞」过场进入工作台；窄屏自动收起左栏。
- **明暗主题**：暖色浅色（米白 `#fbf6ef` + 焦糖橙 `#c9762b`）与暗色，右上角切换并记住选择。
- **响应式**：宽屏顶栏四页签居中；≤900px 改两行顶栏、页签横向滚动；触屏下复选框 / 按钮 / 输入框点击区放大。

### 4.2 四页工作台

![行程页：只读交通 + 底栏四页签 + 对话胶囊](docs/screenshots/v3/plan.png)

**行程页（`#plan`）**

- 逐日时间轴：每站到达 / 离开时刻、停留时长、通勤分钟数；三餐、住宿、天气、每日备注。
- 编辑：拖拽点位换序 / 跨天、天菜单（上移 / 下移 / 加一天 / 清空 / 删除）、多选批量、行内搜点加入、每日备注；防抖自动保存并按服务端重算回填精确时刻。
- 交通只读：页面不提供交通编辑控件；点通勤胶囊 / 交通卡 → 跳到交通页对应路段并高亮 2 秒。
- 其他：顶栏撤销（20 步，Ctrl+Z）、行程体检（规则评分 + 建议）、省钱 / 省时双方案对比（可一键采用）、导出（网页攻略 HTML / Word docx / 加入手机日历 `.ics` / 只读分享链接）、顺路排序与行锁定。

![移动端：两行顶栏 + 清单页](docs/screenshots/v3/mobile.png)

**交通页（`#transport`）** — 大小交通唯一编辑入口

![交通页：城际 booking 卡片 + 市内三层继承 + 高德线路明细](docs/screenshots/v3/transport.png)

- 城际：按天排列的 booking 卡片，支持新增去程 / 返程 / 城际段、编辑（状态 未订 / 已确认 / 已取消、方式、车次、座位、起止日期时间、票价、确认号、链接、旅客、中转段、附件、所属天）、删除二次确认；可拖到别的天，约束随天走；地图上看车站 ⇢ 当天首站。
- 市内三层继承：整趟默认 → 当天方式（跟随整趟 / 步行 / 公交 / 地铁 / 打车 / 自驾）→ 单段方式（跟随当天 / 五模式）+ 酒店往返段；每行标清来源（继承 / 本天 / 单段）与口径（路线 / 估）。
- 路段表：路段按真实地点列出（酒店 / 餐厅 / 景点），展示方式、线路方案、用时、花费、里程、来源。高德明细补全线路名、换乘次数、经停站、步行距离、票价、打车费 / 过路费，悬停可看站点与出入口。
- 预订 ↔ 费用联动：有票价的城际卡一键「记为实际支出」，费用页新增一笔带「来自预订」的账；同一预订只挂一笔、删预订只解绑不删账。
- 高德明细降级：无 Key、超限或失败时保留估算并标「估」；**高德用时只展示，不写回行程时刻**（时间轴仍由 `recalc` 统一重算）；公交未按出发时刻筛班次。

**费用页（`#costs`）**

![费用页：预算 / 预计 / 已记录 / 剩余 + 分类对照 + 明细](docs/screenshots/v3/costs.png)

- 四张 KPI 卡：总预算（行内修改 / 清空）、预计花费（含城际票价 `grand_total`）、已记录（笔数 + 外币提示）、剩余预算；两条进度条，超支变警示色。
- 费用明细按天分组、每组小计；行内编辑金额 / 分类 / 天 / 名称，删除二次确认；「来自预订」小标可点回交通页高亮。
- 分类对照表：门票 / 住宿 / 餐饮 / 交通 / 购物 / 其他，预计、实际、差额对齐。
- **多币种**：11 种币种（CNY / USD / EUR / JPY / HKD / GBP / THB / SGD / KRW / MYR / AUD）；切外币自动取 Frankfurter 汇率并显示来源与日期，取不到提示手填；入账冻结 `rate / rate_source / rate_at`，之后汇率变动不改旧账；所有汇总折算成人民币，预算与预计保持人民币。
- 页头「导出 CSV」带原币金额、币种、汇率、折合人民币列。

![多币种记账：切美元后取汇率并冻结](docs/screenshots/v3/costs-fx.png)

**清单页（`#lists`）**

![清单页：双清单 + 看板 + 箱包栏](docs/screenshots/v3/lists.png)

- 「行李清单 / 行前待办」两个子 tab，各自显示已备 / 总数与进度条；分类分组（行李：证件 / 衣物 / 电子 / 洗护 / 药品 / 其他；待办：预订 / 证件 / 交通 / 住宿 / 行程 / 其他）。
- 条目：大点击区复选框、行内改名与数量、负责人、删除；快速添加（回车保存，同名定位已有行）；`[推荐]` 标只出现在系统推荐且未改动的条目；「隐藏已备」只隐藏已完成行（进度仍按全部算）。
- **页头右侧「模板」**：列出本人模板（套用 / 删除）、把当前清单存为模板（同名同 kind 覆盖，最多 50 个）；套用按文本去重，不覆盖已有勾选态与负责人。
- **页头右侧「导出」**：打印当前清单（`@media print` 只打印清单）、下载 Markdown、下载 CSV。
- **箱包与重量**（仅行李清单）：最多 8 个箱包（名称 / 限重 / 预设色）；条目填单件克重并归箱，箱包卡显示 `已用 / 限重`，超限变警示色；删箱包条目回未分箱、重量保留。
- 生成初稿不放页面按钮：对底部胶囊说「帮我列一份 2 天行李清单」即调 `lists.edit(generate)`；后端 `/lists/generate` 接口保留。

### 4.3 智能体与跨页操作

![费用页对话：说一句「记一笔，午饭 68 元」新增明细](docs/screenshots/v3/chat.png)

- 底部对话胶囊四页常驻；**SSE 流式**返回进度、文本增量、工具调用轨迹与卡片；可展开思考过程看工具名、参数、耗时。
- **15 个 MCP 工具**（见 §6.2）；其中 `transport.edit` / `costs.edit` / `lists.edit` / `itinerary.sort_day` 为跨页工具：只读一次性 `edit_token`，返回整份 plan 或包装，由 `_apply_trip` 统一落库；`transport / costs / lists` 只归一化对应段落、不二次重算。
- 约束写在 `SYSTEM.md`：一轮只改一页、金额与汇率来自用户原话、记账不是付款、清单不是已订；改动进入同一撤销栈。
- 没有模型 Key / 调用失败时进入**降级模式**：规则理解 + 本地编排 + 真实工具，回复末尾明确标注「降级模式」；不会伪装成智能体输出。
- 其他能力：行程体检（`health.py` 规则）、双方案对比（同需求排省钱 / 省时两版）、专家会诊（`expert.convene` 四专家并行）、长期记忆抽取（后台异步，按用户隔离）、会话标题自动概括、会话导出 Markdown、攻略文件生成（HTML + 手写 OOXML 的 docx）、只读分享页（`/share/<token>`）。

### 4.4 顺路排序

- 行程页天菜单「顺路排序（按直线距离）」、行菜单「锁定 / 解锁顺序」（锁定行带小锁图标）。
- `sortday.optimize_order`：住处为起 / 终点锚点（无住宿按开放路径），球面直线距离下最近邻 + 2-opt；只重排未锁定、未 `skipped` 且有坐标的景点，锁定项 / 三餐 / 备注槽位不动；直线总距离净减少 ≥ 0.2 km 才落库，否则返回「已经比较顺路」。
- 落库后仍由 `recalc.recompute` 按真实路网 / 估算重算通勤与时刻；可撤销；不保证全局最优、不调路网矩阵。

---

## 5. 架构与数据

### 5.1 分层

```
浏览器四页（static/planner.html + planner.js + page-transport/costs/lists.js + world.js）
      │  fetch / SSE（Cookie: zx_token）
server.py（ThreadingHTTPServer）
  ├─ 路由 / 鉴权 / 参数校验 / 静态资源 / 只读分享页 / 逐请求用户 Key 覆盖
  ├─ /api/mcp（JSON-RPC）与 /api/chat/stream（SSE）
  └─ _apply_trip：把智能体结果归一化落库
      │
agent/（编排层）
  ├─ local_agent.py：OpenAI 兼容接口 + 自研工具循环（默认）
  ├─ pi_bridge.py：可选 Pi 引擎（JSONL RPC 子进程）
  ├─ fallback.py / nlu.py：无模型时的规则编排
  ├─ checker.py / health.py / experts.py：复核、体检、四专家会诊
  ├─ guide.py / ics.py：攻略 HTML / docx / 日历
  └─ memory.py / titler.py：长期记忆与标题（后台线程继承用户 Key 快照）
      │
mcp/（工具层）
  ├─ registry.py / protocol.py / server_stdio.py（MCP JSON-RPC 与 stdio 入口）
  └─ tools/：15 个工具 + recalc.py（统一重算引擎）、schedule.py、bookings.py、net.py
      │
SQLite（data/zhixing.db）+ 外部服务（open-meteo / OSRM / 高德 / Frankfurter / 模型 API / FlyAI）
```

- **前端**：单页壳 `planner.html`，`planner.js`（壳 + 行程页）、`page-transport.js`、`page-costs.js`、`page-lists.js` 注册到 `window.ZXPages`，通过 `window.ZX` 桥读写状态；`world.js` 负责登录页点阵世界与起飞过场。
- **并发模型**：`ThreadingHTTPServer` + SQLite WAL + 进程级写锁；每个请求线程按登录用户加载 `user_settings` 覆盖（线程局部），不改全局配置；`/api/chat/stream` 在请求线程内阻塞到结束。
- **重算引擎**：`mcp/tools/recalc.py` 根据当前行程重算逐日时刻、通勤（`day.legs` 带起终点类型与坐标）、预算四拆、城际 `intercity_cost` 与 `grand_total`，供各入口统一调用。

### 5.2 数据文件

| 路径 | 内容 |
|---|---|
| `data/zhixing.db` | SQLite：用户、会话、消息、行程、模板、用户设置等（运行时生成，不入库） |
| `data/cities.json` | 9 城离线示例点位（无高德 Key 时兜底） |
| `data/demo_seed.json` | 桌面版首次启动导入的完整示例行程与模板（含记账 / 预订 / 清单 / 箱包） |
| `data/guides/` | 生成的攻略 HTML / docx（URL 仍是 `/static/guides/...`，运行时生成） |
| `data/uploads/`、`data/pi-sessions/` | 上传附件、Pi 会话记录（运行时生成） |
| `data/route_cache.json`、`data/amap_legs_cache.json` | OSRM 城际缓存、高德市内明细缓存（默认 7 天） |

### 5.3 数据库表

| 表 | 用途 / 关键字段 |
|---|---|
| `users` | 账号：`id, username, password_hash, salt, created_at` |
| `tokens` | 登录令牌：`token(PK), user_id, created_at` |
| `sessions` / `messages` | 会话与消息；消息带 `steps_json`、`cards_json` 便于原样重放 |
| `memories` | 长期记忆：`user_id, key, value, source, updated_at`（唯一约束 `user_id, key`） |
| `trips` | 行程：`user_id, title, destination, days_count, start_date, plan_json, pinned, ...` |
| `shares` | 只读分享：`token, trip_id, user_id` |
| `edit_scopes` | 一次性编辑令牌：`token, trip_id, user_id, expires_at` |
| `list_templates` | 用户级清单模板：`user_id, name, kind, items_json` |
| `user_settings` | 用户级设置：`user_id, name, value, updated_at`，主键 `(user_id, name)` |

`trips.plan_json` 存整份行程：`days[]`（点位 / 三餐 / 住宿 / 备注 / `legs[]`）、`bookings[]`、`costs{items,budget}`、`lists{packing,todo,bags}`、`summary`（四拆 / 城际 / `grand_total`）、`local_transport` 等。

---

## 6. API 与工具

### 6.1 HTTP 接口（除 `/api/health`、注册登录、`/api/mcp` 外均需登录）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | `{ok, version}` |
| GET | `/api/status` | 应用名、版本、引擎状态、工具数、统计、最近工具调用 |
| GET | `/api/tools` | 工具清单与 schema |
| POST | `/api/mcp` | MCP JSON-RPC 入口（`tools/list`、`tools/call`） |
| POST | `/api/register` / `/api/login` / `/api/logout` | 注册 / 登录（写 Cookie `zx_token`）/ 退出 |
| GET | `/api/me` | 当前用户 |
| GET / POST | `/api/settings` | 读（脱敏）/ 存当前账号的 Key 与模型名（`user_settings`）；不写服务器 `.env` |
| GET | `/api/fx?currency=USD` | 汇率（1 外币 = X CNY；CNY 直接 `1/fixed`；Frankfurter 缓存 12h） |
| GET / POST | `/api/memories`、`/api/memories/delete`、`/api/memories/clear` | 长期记忆读写删清 |
| POST | `/api/chat`、`/api/chat/stream`、`/api/chat/abort` | 一次性对话（测试）/ SSE 流式对话 / 打断 |
| POST | `/api/upload` | 上传附件并解析文本 |
| POST | `/api/guide` | 生成攻略 HTML / docx |
| POST | `/api/compare` | 省钱 / 省时双方案对比 |
| GET / POST | `/api/sessions`、`/api/sessions/<id>/messages`、`/rename`、`/export`、DELETE | 会话管理 |
| POST / GET | `/api/trips` | 新建 / 列表 |
| GET / PATCH / DELETE | `/api/trips/<id>` | 取行程 / 重算并保存（返回 `plan + diff`）/ 删除 |
| POST | `/api/trips/<id>/check` | 行程体检 |
| GET | `/api/trips/<id>/ics` | 导出 `.ics` 日历 |
| POST | `/api/trips/<id>/share` | 生成只读分享链接 |
| PATCH | `/api/trips/<id>/costs` | 费用与预算（不触发重算） |
| PATCH | `/api/trips/<id>/lists` | 清单 `packing / todo / bags`（不触发重算） |
| POST | `/api/trips/<id>/lists/generate` | 规则生成清单初稿 |
| POST | `/api/trips/<id>/lists/templates`、`/lists/apply-template` | 存模板 / 套用模板 |
| GET / DELETE | `/api/list-templates?kind=packing`、`/api/list-templates/<id>` | 本人模板列表 / 删除（他人模板 404） |
| POST | `/api/trips/<id>/sort-day` | 一天的顺路排序 |
| POST | `/api/trips/<id>/legs/enrich` | 高德市内路段明细（`details / pending / failed`） |
| GET | `/share/<token>` | 免登录只读攻略页 |

### 6.2 MCP 工具（15 个）

| 工具 | 作用 |
|---|---|
| `geocode.search_city` | 城市 / 地名 → 经纬度与行政区 |
| `weather.get_forecast` | 未来 1–16 天天气与出行建议（open-meteo） |
| `poi.search_places` | 城市内关键词搜地点（高德；无 Key 用示例数据） |
| `poi.get_detail` | 单地点详情（营业时间 / 评分 / 人均 / 照片） |
| `poi.geocode` | 地址 → GCJ-02 坐标 |
| `route.plan_route` | 城际真实里程与耗时（OSRM，只接受城市级地名） |
| `hotel.search` | 酒店检索（按档位估算价格） |
| `hotel.quote` | 飞猪实时房价（需 `FLYAI_API_KEY` / FlyAI CLI） |
| `itinerary.build_plan` | 从零生成逐日行程与四项预算 |
| `itinerary.revise` | 在现有行程上增删换点（凭 `edit_token`） |
| `itinerary.sort_day` | 一天的顺路排序（最近邻 + 2-opt） |
| `transport.edit` | 市内方式三层（`set_mode`）/ 城际 booking 增改删 |
| `costs.edit` | 实际花费增改删 / 改预算；外币取汇率 |
| `lists.edit` | 清单生成 / 增删勾选 / 清空 / 存套模板 |
| `expert.convene` | 四专家并行会诊（模型自行决定是否调用） |

外部客户端也可通过 `mcp/server_stdio.py`（stdio MCP）接入同一注册表。

---

## 7. 测试与验收

```bash
python -m unittest discover -s tests -p "test_*.py" -v     # 离线单测
python tests/acceptance.py                                 # 对真实运行服务发 HTTP 断言
# tests/ui_check.js：登录后在页面控制台粘贴或注入执行（真实 DOM 回归）
```

2026-12-20 实跑结果：

- **单元测试**：6 个文件 **113 例全过**（约 0.1 秒，全部离线，mock 网络与 `db`，不读写真实数据库）

| 文件 | 覆盖模块 | 用例 | 重点 |
|---|---|---|---|
| `tests/test_costs.py` | `mcp/tools/costs.py` | 29 | 归一化；金额 / 分类 / 天校验；预算；含城际汇总；预订关联唯一；多币种冻结汇率 |
| `tests/test_lists.py` | `mcp/tools/lists.py` | 33 | 去重与上限；天气 / 场景生成；`merge` 保留勾选；模板快照与套用；箱包限重与重量汇总 |
| `tests/test_transport.py` | `mcp/tools/transport.py` + `recalc` | 24 | 三层继承；booking 增改删；路段使用真实酒店 / 餐厅名；工具不写库；删预订解绑账目；重算保留费用清单 |
| `tests/test_sort.py` | `mcp/tools/sortday.py` | 12 | 最近邻 + 2-opt、锁定槽位、三餐 / 备注不动、阈值与 `changed:false` |
| `tests/test_fx.py` | `mcp/tools/fx.py` | 8 | 解析、缓存命中、CNY 不联网、异常转中文、币种白名单 |
| `tests/test_amap_legs.py` | `mcp/tools/amap_legs.py` | 7 | 公交 / 步行 / 驾车明细解析、缓存命中、限速与重试、失败降级 |

- **HTTP 验收**：159 项中 **158 通过 / 0 失败 / 1 跳过**。AC-11「雨天点位优先室内」依赖预报窗口内出现降水概率 ≥60% 的日子，本次未出现，属条件未触发而非失败，输出会单列跳过原因。
- **浏览器回归**：`tests/ui_check.js` **13/13**——页签与 hash、只读胶囊跳转高亮、记账落库与撤销、清单添加勾选与两次撤销、交通改方式与撤销，结束自动恢复行程。

---

## 8. 部署与分发

### 8.1 源码方式

```bash
python server.py                       # 本机 127.0.0.1:8000
BIND=0.0.0.0 python server.py          # 局域网 / 手机同屏访问
PORT=8080 BIND=0.0.0.0 python server.py
```

公开访问的安全前提：如服务器 `.env` 配了共享 Key，务必设 `DISABLE_SIGNUP=1` 并改 `DEMO_PASSWORD`，否则访客会消耗你的额度；更推荐不配服务端 Key，让每个用户用自己账号的设置页 Key（v3.1.0 起支持按账号隔离）。

### 8.2 Windows 免安装 exe

- **下载**：[Releases · v3.1.0](https://github.com/zayuchips/zhixing-travel-agent/releases/tag/v3.1.0) → `Zhixing-Windows-x64.zip`（约 44 MB；附 `.sha256` 校验文件）。
- **形态**：PyInstaller onedir，解压后 `Zhixing.exe` + `_internal/`（总计约 113 MB）。内置 Python 运行时、**Node 22 运行时与 flyai CLI 单文件 bundle**（MIT，附许可证说明），目标机无需安装 Python / pip / Node / flyai。
- **使用**：解压到任意可写目录（不要放 `Program Files`），双击 `Zhixing.exe`——起本地服务（8000 被占自动尝试 8001–8030）并自动打开默认浏览器；已有实例在跑时只打开浏览器；关闭控制台窗口即停服。请整文件夹拷贝，不要只拷 exe。
- **数据与 Key**：数据库 / 上传 / 缓存 / 攻略写 exe 同级 `data/`，配置写 exe 同级 `.env`；随包 `.env` 只有非密钥默认（阿里云百炼兼容接口 + `deepseek-v4.1-flash`）。**不含任何 Key**——模型 / 高德 / 飞猪 Key 在应用「设置」里按账号填写。首次启动自动建库、建 `demo / demo1234` 并导入两份示例行程与一个模板。
- **飞猪实时房价**：内置 Node + flyai 后，目标机只需联网并在设置页填自己的 `FLYAI_API_KEY`（或本机已有 `~/.flyai/config.json`）；缺失时会提示查询失败，住宿价仍可手填。
- **重新构建**（需本机有 Python 3.13、Node 22、`npm i -g @fly-ai/flyai-cli`）：

```bat
python -m pip install pyinstaller
scripts\build_exe.bat
```

`build_exe.bat` 先跑 `scripts/prepare_vendor.py`（把本机 `node.exe` 与 `flyai-bundle.cjs` 拷进 `vendor/flyai/`，该目录已 gitignore），再执行 PyInstaller（`--onedir --console`，把 `static / SYSTEM.md / data/cities.json / data/demo_seed.json / vendor` 打进包）。

- **注意**：未做代码签名，首次运行 SmartScreen 可能提示「更多信息 → 仍要运行」；默认保留控制台窗口看日志与停服。

### 8.3 WorkBuddy 在线预览

- 链接：https://zhixing-travel-54058.app.workbuddy.host/?sharecode=CBWLPIWJTA
- 部署目录是精简副本（不含本地测试库、文档与二进制），`.env` 只有非密钥默认；`PORT` 由平台注入时 `config.py` 自动绑 `0.0.0.0`。
- **演示账号的预置数据**：`demo / demo1234` 名下有两份完整示例——「成都 5 天 · 熊猫与火锅」（2026-12-28 ~ 2027-01-01，去程高铁 + 返程川航、22 笔记账含 1 笔 USD 冻结汇率、24 项行李 / 10 项待办 / 3 个箱包、预算 ¥5,000）与「泉州 2 天行程」（2026-12-26 ~ 12-27，双程高铁、11 笔记账、15 项行李 / 6 项待办 / 2 个箱包、预算 ¥1,200），另有 3 个清单模板；数据库路径由线上 `.env` 的 `DB_PATH=data/zhixing_demo_live.db` 指定，与本地开发库分开。
- **三个 Key 在线均可用**：访问者注册自己的账号后，在「设置」填模型 Key / 高德 Key / 飞猪 Key，存入 `user_settings` 按账号隔离。模型对话实测能调工具查天气；高德 Key 让交通页补全公交 / 地铁线路明细；在线部署目录额外携带 `vendor/flyai/flyai-bundle.cjs`（68 KB，不在仓库内），由托管沙箱自带的 Node 执行，飞猪实时房价同样能出真实报价（不填时走随包默认额度，建议填自己的 Key）。
- **不填 Key 时**：四页工作台、记账、模板导出、顺路排序与规则降级对话照常可用；高德 POI 回退本地示例数据，交通页路段只显示估算值并标「估」。
- **在线限制**：模型对话需沙箱能出网访问模型接口；沙箱更换数据库文件后旧 `-wal` 残留会让库异常，重新发布时换新库文件名即可；演示账号是共享的，任何人改动都会保留，需要恢复初始数据时重新发布即可；数据可能随重新发布被覆盖，定位是演示而非生产。

### 8.4 分发渠道

- **GitHub Releases**：exe 压缩包 + `.sha256` 作为附件发布，随 tag `v3.1.0` 版本化；仓库本身不提交大二进制（`dist/`、`build/`、`vendor/` 在 `.gitignore`）。
- **GitHub Packages**：npm / Maven / NuGet / Docker 等包仓库，不用于挂 exe；以后若要做容器镜像部署可推送 `ghcr.io`，当前课程交付不需要。

---

## 9. 项目结构

```
zhixing-travel-agent/
├─ server.py                HTTP 服务、路由、鉴权、SSE、_apply_trip、静态资源
├─ config.py                配置（冻结模式路径 / PORT 自动绑定 / 用户级覆盖）
├─ db.py                    SQLite 封装（10 张表）
├─ desktop.py               桌面启动器（exe 入口：选端口 + 开浏览器 + 首次示例数据）
├─ SYSTEM.md                智能体系统提示词与跨页规则
├─ requirements.txt         无第三方依赖的说明
├─ .env.example             配置模板（不含真实 Key）
├─ agent/                   编排层：local_agent、pi_bridge、fallback、nlu、checker、health、experts、guide、ics、memory、titler、attachments
├─ llm/                     模型 Provider 封装
├─ mcp/                     registry / protocol / server_stdio / net / tools
│  └─ tools/                geo、weather、poi、route、hotel、fliggy、itinerary、revise、transport、costs、lists、sortday、fx、amap_legs、experts、recalc、schedule、bookings
├─ static/                  前端：planner.html / planner.js / page-transport.js / page-costs.js / page-lists.js / world.js / *.css
├─ data/                    cities.json、demo_seed.json（运行库 / 缓存 / 攻略 / 上传不入库）
├─ tests/                   6 个 unittest 文件 + acceptance.py + ui_check.js
├─ scripts/                 build_exe.bat、prepare_vendor.py、migrate_rows.py、migrate_transport.py
├─ docs/
│  ├─ 需求规格说明书.md      含 Beta 增量与收口变更
│  ├─ sprint-log.md         Beta 每日冲刺日志
│  ├─ BMPT-Beta冲刺计划.md    Beta 计划
│  ├─ 团队展示与选题报告.md / 博客-发布版.md / 博客随笔*.md
│  ├─ screenshots/v3/       当前版本界面截图
│  └─ alpha/                Alpha 答辩课件与 vlog
├─ benchmark/               ChinaTravel benchmark 可行性实验（不参与主流程）
└─ render.yaml              Render Blueprint（仅 Python，走降级模式；完整在线推荐上面的托管方式）
```

---

## 10. 已知局限

1. **不导航、不订票、不支付**：只做规划、记录与导出；所有「已记录 / 记为实际支出」都是记录，不代表付款或已下单。
2. **公交 / 地铁不是实时班次**：高德明细提供线路 / 换乘 / 站点 / 票价 / 用时，但未传出发时刻筛班次；高德用时只展示，不回写景点到达时刻。
3. **步行 / 打车 / 公交仍可能退估算**：无高德 Key 或超限时按平均速度 / 直线距离估算并标「估」；步行折算按 4.8 km/h。
4. **门票与房价不保证准确**：门票取高德人均消费字段（多数为空），不编造；酒店默认按档位估算，实时价需飞猪 Key。
5. **营业时间多数拿不到**：高德 `open_time` 对景点普遍为空；有值才校验，没值标「营业时间未取到」并按类型兜底；周一闭馆只提示不硬判。
6. **天气只有 16 天**：更远日期显示「暂无预报」，不拿气候平均值猜。
7. **顺路排序是启发式**：球面直线距离的最近邻 + 2-opt，不调路网矩阵、不保证全局最优；净收益 < 0.2 km 不改动。
8. **多币种只作用于实际花费**：预计、预算、`grand_total` 与体检仍是人民币；汇率入账冻结，不支持历史汇率回溯。
9. **清单模板 / 箱包是单用户资源**：没有共享模板、可见性分级或多人分箱。
10. **重排挤点仍是「先执行、可撤销」**，不是「先建议再执行」；专家会诊实录未迁入四页工作台（作为工具 / 旧会话能力保留）。
11. **不是多人协作产品**：没有实时协同、成员权限、分账结算、社区分享，也不支持导入小红书 / 马蜂窝等平台的图文攻略。
12. **单机 SQLite**：无连接池、无限流、无并发压测；`ui_check.js` 尚未接入 CI；没有找回密码。
13. **在线预览限制**：模型对话需沙箱可出网；演示账号为共享的演示数据，改动会保留、重新发布可能覆盖；定位是演示而非生产。飞猪在线依赖托管沙箱自带的 Node（部署目录随附 flyai bundle），若迁移到没有 Node 的环境则实时房价不可用、可手填。
14. **桌面版体积**：约 113 MB 主要来自内置 `node.exe`（83 MB），只在点「实时价」时启动子进程，不影响启动速度。

---

## 11. 文档与版本记录

**文档**

| 文档 | 内容 |
|---|---|
| [docs/需求规格说明书.md](docs/需求规格说明书.md) | 需求、非功能需求、验收标准；第 10 章为 Beta 增量与 V1.5 收口变更 |
| [docs/sprint-log.md](docs/sprint-log.md) | Beta 冲刺每日记录（做了什么 / 卡点 / 决策） |
| [docs/BMPT-Beta冲刺计划.md](docs/BMPT-Beta冲刺计划.md) | Beta 计划与扩展项 |
| [docs/团队展示与选题报告.md](docs/团队展示与选题报告.md)、[docs/博客-发布版.md](docs/博客-发布版.md) | 选题与课程博客 |
| [docs/screenshots/v3/](docs/screenshots/v3/) | 当前版本界面截图（本文所用） |

**版本记录（摘要）**

| 日期 | 版本 | 主要内容 |
|---|---|---|
| 2026-12-20 | **v3.1.0** | Windows 免安装 exe（内置 Python + Node 22 + flyai，数据写 exe 同级目录）；`desktop.py` / `build_exe.bat`；设置页 Key 按账号存 `user_settings`（线程级隔离）；有 `PORT` 时默认监听 `0.0.0.0`；WorkBuddy 在线预览；GitHub Release 发布 |
| 2026-12-16 – 12-19 | **v3.0.0** | Beta 四页工作台（行程 / 交通 / 费用 / 清单）+ hash 路由 + 移动端顶栏；交通 booking 与市内三层、预订↔费用联动、高德市内线路明细、费用预算 / 预计 / 实际 / 多币种冻结汇率、双清单 + 模板 + 箱包 + 导出、顺路排序；跨页工具 4 个（共 15 个）；分栏登录页与起飞过场；移除短信导入与清单页多余按钮；修复退出登录 501；单测 113 / 验收 158 通过 + 1 跳过 |
| 2026-12-02 – 12-06 | **v1.1 – v2.9** | Alpha 冲刺与工作台化：三面板工作台、行程持久化与 `recalc` 重算、拖拽 / 跨天 / 体检 / 双方案对比 / 只读分享；预订式住宿与大交通、OSRM 真实路网、市内交通三层继承、booking 实体、飞猪实时价、历史行程管理 |
| 2026-11-07 – 11-08 | **初始版** | 高德 POI / 天气 / OSRM 路线工具、对话 + 卡片、降级模式、攻略文件交付、多位专家会诊 |

---

## 12. 团队与声明

| 成员 | 学号 | 主要分工 |
|---|---|---|
| 段翔晖 | 3124004167 | 后端 / 工具层：MCP 工具、重算引擎、跨页接口、高德明细、测试协同 |
| 王尉人 | 3124004180 | 前端 / 全栈：四页工作台、登录与动效、交互与样式、桌面打包与在线托管 |
| 谢毕护 | 3124004186 | 测试 / 部署：单元测试、HTTP 验收、浏览器回归、降级验证 |
| 封超 | 3124004168 | 产品 / 文档 / 清单页：清单交互与样式、口径与文案、需求文档与博客 |

**声明**

- 本项目代码由小组独立实现；使用的公开接口为 open-meteo（天气）、OSRM（路网）、高德开放平台（POI / 线路明细，需自行申请 Key）、Frankfurter（汇率）、阿里云百炼等 OpenAI 兼容模型接口（需自行申请 Key）、FlyAI（飞猪实时价，需自行申请 Key）。
- `data/cities.json` 的示例点位由小组整理，仅作无 Key 时的离线演示数据。
- 桌面包内置的 Node.js 与 `@fly-ai/flyai-cli`（含其 `flyai-bundle.cjs`）均为 MIT 许可，随包附 `README.txt` 与 `LICENSE-node.txt`；`vendor/` 不进入 Git 仓库。
- 仓库不含任何真实 Key；`.env` 已被忽略，请使用 `.env.example`。
