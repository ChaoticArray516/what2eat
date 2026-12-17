# 项目结构与前后端分层

本文件说明「今天吃什么」小程序仓库中每个目录的职责，重点是**哪些属于前端组件、哪些属于前端代码、哪些属于后端代码**。

## 结论速览

这是一个**微信原生小程序 + 云开发（Serverless）**项目：没有独立的服务端工程，也没有传统意义的「后端目录树」。

- **前端组件**：`components/`、`custom-tab-bar/`（外加共享模板 `styles/`）。
- **前端代码**：`pages/`、`utils/`、`images/`，以及根目录的 `app.js` / `app.json` / `app.wxss` 与各 `*.json` 配置。
- **后端代码**：**只有 `cloudfunctions/`**。云数据库、云存储、定时触发器是云端资源，不在仓库里。
- **工程辅助（不进包）**：`scripts/`、`artifacts/`、`docs/`、`.workbuddy/`，以及根目录的规范/说明文件。

`project.config.json` 用两行配置锚定了前后端边界：

```json
"compileType": "miniprogram"          // 根目录整体按小程序编译
"cloudfunctionRoot": "cloudfunctions/" // 后端代码根目录
```

## 技术栈与运行形态

| 项 | 值 |
| --- | --- |
| 编译形态 | `compileType: miniprogram`（原生小程序） |
| 渲染引擎 | Skyline（`app.json` 的 `renderer: skyline`） |
| 组件框架 | glass-easel（`componentFramework: glass-easel`） |
| 前端 SDK | `wx.cloud.*`（客户端调用云开发） |
| 后端 SDK | `wx-server-sdk ~2.6.3`（云函数侧，管理员权限） |
| 云环境 | `wx.cloud.init({ env })`，环境 ID 在 `utils/env.js` 的 `CLOUD_ENV` |
| AppID | `project.config.json` 的 `appid` |

前端跑在微信客户端里，后端跑在微信云开发的云端 Node.js 环境里，二者通过 `wx.cloud` 的**数据库直连**和 `callFunction` 交互。

## 分层总览

```text
WhatToEat/
│
│  ── 前端组件 ──────────────────────────────────
├── components/              可复用自定义组件（导航栏 + vant spike 副本）
├── custom-tab-bar/          自定义 tabBar（框架硬性要求放根目录）
├── styles/                  共享 tabbar 模板与样式（template，非组件）
│
│  ── 前端其余代码 ──────────────────────────────
├── pages/                   16 个页面，每个 .js/.json/.wxml/.wxss 四件套
├── utils/                   14 个前端业务逻辑 / 工具模块（含数据层）
├── images/                  tabbar 图标 + 心情贴纸
├── app.js                   全局入口：bootstrap、云同步初始化、错误兜底
├── app.json                 页面注册、window、tabBar、渲染引擎配置
├── app.wxss                 全局样式
├── sitemap.json             索引配置
├── project.config.json      编译 / 上传配置（含 packOptions.ignore）
├── project.private.config.json
│
│  ── 后端代码 ──────────────────────────────────
├── cloudfunctions/          3 个云函数（唯一后端代码目录）
│   ├── feedbackSubmit/      反馈写库 + 企微/飞书机器人通知
│   ├── reminderPush/        定时扫描提醒并下发订阅消息（含 lib/ 副本）
│   └── syncBatch/           批量补传（一次 upsert ≤200 条）
│
│  ── 工程辅助：不进包 ──────────────────────────
├── scripts/                 ETL(Python) + QA(.mjs) 脚本
├── artifacts/               数据产物 / QA 报告 / 样本（json + md）
├── docs/                    设计与部署文档（本文件所在目录）
├── .workbuddy/              项目记忆与本地测试
├── AGENTS.md / README.md / LICENSE
└── .editorconfig / .prettierrc / .prettierignore / .gitattributes / .gitignore
```

> `scripts/`、`artifacts/`、`docs/`、`.workbuddy/`、`README.md`、`LICENSE`、`AGENTS.md`、`.editorconfig`、`.prettierrc`、`.prettierignore`、`.workbuddy`、`preview` 均在 `packOptions.ignore` 中，上传时会被排除。

## 一、前端组件

### `components/` — 真正的可复用组件目录

| 子目录 | 内容 | 用途 |
| --- | --- | --- |
| `navigation-bar/` | `.js/.json/.wxml/.wxss` 四件套 | 自定义导航栏（全局 `navigationStyle: custom`），被**全部 16 个页面**通过 `usingComponents` 引用 |
| `spike-vant/vendor/` | `card/`、`checkbox/`、`icon/`、`info/`、`stepper/`、`tag/` 六个组件 + `common/`、`mixins/`、`wxs/` 辅助 + `LICENSE` | vant 组件库的验证性 spike 副本 |

引用方式（各页 `.json`）：

```json
{ "usingComponents": { "navigation-bar": "/components/navigation-bar/navigation-bar" } }
```

`components/spike-vant/` 与 `pages/spike-vant/` 是配套的验证性试验：按已签裁决 **D-01（V1 原生组件优先）**，V1 不引入 vant，这两处仅保留失败证据，不是主干组件。

### `custom-tab-bar/` — 框架约定的自定义 tabBar

- `app.json` 里 `tabBar.custom: true`，框架**只去项目根目录**找 `custom-tab-bar/`，共 4 个文件（`index.js/.json/.wxml/.wxss`）。
- 本项目里它是 **0 尺寸空壳**（`index.json` 的 `usingComponents` 为空）：Skyline 下组件宿主的命中区与 `fixed` 不一致，组件里的条子点不动。
- 真正显示的悬浮条由 4 个 tab 页用 `styles/tabbar.wxml` 自渲染，见下。

### `styles/` — 共享模板（不是组件）

| 文件 | 被谁使用 |
| --- | --- |
| `tabbar.wxml` | `index`、`dishes`、`records`、`profile` 四个 tab 页 `<import src="/styles/tabbar.wxml" />` |
| `tabbar.wxss` | 上述四页 `@import` |

`styles/` 里只有 2 个文件（一个 `.wxml` 模板、一个 `.wxss` 样式），是 WXML `template` + 样式复用，不是自定义组件。

## 二、前端其余代码

### `pages/` — UI 主体（16 个页面）

`app.json` 的 `pages` 注册了 16 个页面，每个目录固定 `.js/.json/.wxml/.wxss` 四件套：

| 分组 | 页面 |
| --- | --- |
| 4 个 tab | `index`（首页）、`dishes`（菜谱）、`records`（记录）、`profile`（我的） |
| 菜品 | `dish-form`、`dish-detail` |
| 记录 | `record-form` |
| 提醒 | `reminders`、`reminder-form` |
| 签到 | `checkins`、`checkin-form` |
| 其他 | `report`、`places`、`feedback`、`about` |
| 试验 | `spike-vant` |

`tabBar.list` 的 4 项与图标路径在 `images/tabbar/`。

### `utils/` — 前端业务逻辑与数据层（14 个模块）

全部是**前端**代码，跑在小程序 JS 引擎里：

| 模块 | 职责 |
| --- | --- |
| `store.js`（约 2481 行） | **唯一数据入口**：本地缓存 + 云同步四件套 + 记录按年分片；是唯一引用 `wx.cloud.database()` 的前端文件 |
| `env.js` | `CLOUD_ENV` 云环境 ID |
| `recipes.js` | 220 道推荐菜谱静态常量（跟版本走，不进云数据库） |
| `pick.js` | 加权抽签（评分/间隔/频次） |
| `lunar.js`、`festival.js` | 农历换算、节日库 |
| `reminder.js`、`notify.js`、`subscribe.js` | 提醒触发计算、订阅消息模板、额度管理 |
| `checkin.js`、`report.js`、`quotes.js` | 签到统计、月报、文案 |
| `tabbar.js`、`version.js` | tabBar 数据、版本号（`APP_VERSION`） |

### 根目录前端文件

- `app.js`：`App()` 入口——`store.bootstrap()`、注册 `onCloudError` 提示、`wx.cloud.init()`、`store.syncFromCloud()`，以及 `onHide` 时 `flushCloudQueue()`。
- `app.json`：`pages` 注册、`navigationStyle: custom`、Skyline 渲染选项、`tabBar.custom: true`、`lazyCodeLoading: requiredComponents`。
- `app.wxss`：全局样式。
- `sitemap.json`：`sitemapLocation` 指向的索引配置。
- `project.config.json` / `project.private.config.json`：编译与上传配置（含 `appid`、`cloudfunctionRoot`、`packOptions.ignore`）。

## 三、后端代码（唯一目录 `cloudfunctions/`）

3 个云函数，全部 `require('wx-server-sdk')` 并 `cloud.init({ env: cloud.DYNAMIC_CURRENT_ENV })`，以**管理员权限**访问云端资源。

| 云函数 | 主要职责 | 关键实现 |
| --- | --- | --- |
| `feedbackSubmit/` | 意见反馈写 `feedbacks` 集合 + 通知推送 | 服务端校验长度/类型/图片数量/`cloud://` 归属；企微 + 飞书机器人（`https`/`crypto`），飞书签名 HMAC-SHA256；地址走环境变量 `FEEDBACK_WEBHOOK` |
| `reminderPush/` | 定时推送日期提醒 | 每 5 分钟触发，扫描窗口内命中、触发日匹配、额度足够的提醒，下发订阅消息并写 `lastPushed` 防重复；`config.json` 配 openapi 权限与定时触发器 |
| `syncBatch/` | 批量补传 | 客户端一次塞几十上百条，服务端 `id in [...]` 一次查重再循环 upsert，1000 条从 1000+ 次往返降到 10 次左右；只认四个业务集合白名单，每条按 OPENID 圈定 |

`reminderPush/lib/`（`config.js`、`lunar.js`、`notify.js`、`reminder.js`）是 `utils/` 对应文件的**手工副本**，改前端必须同步复制，属于后端运行代码。

### 云端资源（不在仓库里）

云数据库集合（`dishes`、`meal_records`、`user_settings`、`reminders`、`daily_checkins`、`error_logs`、`feedbacks`）、索引、云存储（反馈图片）、`reminderPush` 的定时触发器与云函数环境变量，都在微信云开发控制台/云端配置，仓库里只有 `config.json` 和 `docs/deploy.md` 的记录。

## 四、前后端交互链路

前端通过两条通道访问后端能力：

```text
pages/*、utils/*（前端）
      │
      ├─ wx.cloud.database().collection(...)   直连云数据库（ACL 控制，PRIVATE / ADMINONLY）
      │     集中在 utils/store.js
      │
      └─ wx.cloud.callFunction({ name, data })  调用云函数
            ├─ utils/store.js:497      → syncBatch       （≥20 条走批量补传）
            └─ pages/feedback/feedback.js:178 → feedbackSubmit（反馈不直写数据库）
```

`reminderPush` 不由前端调用，而是云端定时触发器驱动。

## 五、易混淆点速查

| 疑问 | 答案 |
| --- | --- |
| `styles/` 是组件吗 | 不是，`tabbar.wxml` 是 `<template>`，被 4 页 `<import>` |
| `custom-tab-bar/` 为什么在根目录 | 框架硬性要求；本项目是空壳，真条子在 `styles/tabbar.wxml` |
| `cloudfunctions/reminderPush/lib/` 是前端代码吗 | 不是，是后端运行的手工副本 |
| `utils/store.js` 有 `wx.cloud` 算后端吗 | 不算，是前端数据层，只是调用云 SDK 的客户端 |
| `scripts/` 会被打包上传吗 | 不会，`packOptions.ignore` 已排除（同 `artifacts/`、`docs/`、`.workbuddy/`） |
| 有传统后端服务/服务器吗 | 没有，后端是微信云开发的云函数 + 云数据库 + 云存储 |

## 附：相关文档

- `docs/data-model.md`：数据模型与目录树（含各页面/工具职责注释）
- `docs/sync.md`：云同步机制
- `docs/deploy.md`：云函数与触发器部署
- `docs/reminder-engine.md`：提醒引擎
- `docs/privacy.md`：隐私合规
