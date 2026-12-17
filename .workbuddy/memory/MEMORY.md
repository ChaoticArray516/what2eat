# WhatToEat 项目长期记忆

## 2026-12-17：用户确认的后续开发约定
- 前端：微信小程序原生 WXML/WXSS；布局、间距等界面尺寸用 `rpx`；遵循微信小程序设计规范；后续开发引入 Vant Weapp 组件。原生页面结构不变，不改用 WebView。
- 后端：Node.js 云函数 + 微信云数据库。云函数源码在 `cloudfunctions/`，`utils/store.js` 是现有客户端数据入口，调用云 SDK 不等于后端。
- Vant 是后续开发的新裁决，不继续沿用「Vant 只留失败试验」作为禁用口径；原 `pages/spike-vant/` 与 `components/spike-vant/` 仍是历史试验，不代表已正式接入。引入前按实际 Skyline/glass-easel 环境逐个验证组件渲染、交互与包体；尚未安装依赖、迁移旧页或发布。

## 工程与 UI
- 当前检出以根 `app.json` / `project.config.json` / `utils/env.js` 为准，不信旧绝对路径或旧环境标识；后续施工以 `AGENTS.md`、已签裁决及实际 Gate 为准。Skyline 布局用 Flex，不依赖不完整的 Grid。
- 根 `custom-tab-bar/` 四文件是框架占位；真正悬浮条在 `styles/tabbar.wxml/.wxss`，四个 Tab 页分别导入。改共享条要核对四页路径和命中；状态文字放 `aria-label`，不只靠颜色或 `aria-selected`，纯拦冒泡容器不单加语义。
- 页面日期在 onLoad/onShow 现算；记录/报告切月后不强制跟今天，主动回本月恢复跟随。记录页 `todayEmpty` 须排除 selected，选中白字规则要盖过今天/纪念日样式。节日 `food` / `line` 二选一。
- 版本唯一来源 `utils/version.js`；仅用户明确要求才升版，不顺手上传、提审、提交或推送。CLI preview/upload 不保证运行时引用，应核对路径并用微信工具/真机验收。`.workbuddy` 不删除，记忆不写凭据。

## 数据、安全与云端
- 本地先写，云端串行；同步顺序：补传 outbox → 清墓碑 → 补额度 → 增量拉取。仅 `set()` / `removeKey()` 让读缓存失效；缓存数组排序前 `.slice()`。记录按年分片，只经 `getRecords()` / `writeRecordShards()` 读写；年份集合变化回退全量。
- 增量按 `updatedAt`、`_id` 稳定排序，水位回退 10 分钟，记录最大已见时间；同步集合建 `_openid + updatedAt` 复合索引。菜品统计按用餐记录重算，拉取后的自愈不 bump 时间或回写云端。页面 onShow 常用 `syncThen(cb)`。
- `syncBatch` 走业务白名单，逐条按调用者 OPENID 约束并显式写 `_openid`，仅旧数据才覆盖；函数未部署时客户端可降级。反馈只收可选邮箱并说明用途，不收微信号/QQ/手机号；`feedbackSubmit` 校验并写管理员集合，通知失败不影响已入库反馈。
- 客户端额度只做原子加法，不覆盖云值；云函数原子扣，43101 清旧额度。订阅申请必须由 tap 同步触发，不能先等网络。普通提醒用公历，农历纪念日及旧记录保留原语义，`computeLunarState` 编辑场景显式传 `noRoll`；触发签名变更才清 `lastPushed`。
- `reminderPush` 触发器走微信 IDE；更新代码不重建函数，部署效果以云端日志验证。`utils/{reminder,lunar,notify}.js` 改动后同步云函数 `lib/` 对应副本并跑一致性测试；模板变更后用户需重新授权。
- 当前检出的 `utils/recipes.js` 为随版本发布的 220 道静态菜谱；后续完整菜谱云化按现行 Gate 和裁决，不把旧实现当新生产口径。收藏判重用 `fromRecipe` + `nameKey()`。

## 验证与文档
- 先确认检出的测试入口：有统一 QA 时按 `AGENTS.md` 跑；现有项目的 `.workbuddy/tests/` 为本地回归，不删除；假云库需同步支持新增查询操作符。打包以 `packOptions.ignore` 为准。
- 前后端分层参见 `docs/architecture.md`；同步、数据、提醒和部署细节分别见 `docs/sync.md`、`docs/data-model.md`、`docs/reminder-engine.md`、`docs/deploy.md`。历史操作经验在对应日期日志。
