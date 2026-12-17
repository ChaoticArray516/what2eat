# AGENTS — 「今天吃什么」生产工程与项目路由规则

本文件位于 `workspace/`。项目根目录是 `F:/takushoku/projs/what2eat/`；未特别说明的路径均相对项目根目录。

## 1. 开工必读与权威顺序

每次接到任务，先核对文件系统与 Git，再按顺序读取当前任务所需内容：

1. `prompts/ai.md`：原始红线、架构、Schema 与 Stage 0～5。
2. `prompts/code_artifact.md`：MVP、个人主体、变现与合作边界。
3. `prompts/dev_piplines/to-do-list.md`：当前事实、已签裁决、任务依赖、Gate 与执行顺序。
4. `pipeline_state.json`：机器可读的当前阶段、Gate、阻塞和证据快照。
5. `prompts/chat/00_orchestrator.md` 及当前阶段提示词。
6. 扩展需求按分支读取：
   - 产品反馈与双画像验收：`prompts/dev_piplines/extend/01_product_feedback.md`。
   - M1～M7 功能拆解：`prompts/dev_piplines/extend/02_feature_implementation.md`。
   - 合并、性能、提醒和工程约束：`prompts/dev_piplines/extend/03_engineering_constraints.md`。

权威冲突由总控单收口。最新微信官方文档用于校正 API、权限和审核口径，不能放宽项目红线。扩展文档中的旧状态、旧路径和候选技术方案须先与已签裁决核对。

## 2. 已签施工口径

D-01～D-09 已由用户确认，后续变更必须留下新的明确裁决：

| 编号 | 当前口径 |
|---|---|
| D-01 | 后续页面使用原生 WXML/WXSS，界面尺寸用 `rpx`，遵循微信小程序设计规范，并引入 Vant Weapp。旧 vant spike 保留为历史验证证据，不直接用于生产；拟引入的组件须在实际渲染环境验证。页面级 WebView 降级须重新裁决 |
| D-02 | 公共 `recipes` 只读；个人 `dishes` 可增删改；投稿进入人工审核记录 |
| D-03 | 推荐优先复用本地加权随机；未来云化需单独评审 |
| D-04 | 保留签到与买菜提醒联动；记录/门店/报告收进“更多工具”；位置权限按实际场景声明 |
| D-05 | 周计划激励视频解锁 1 次，0.99 元永久解锁 |
| D-06 | 4 Tab 为 `index/shopping-list/dishes/profile`；周计划二级入口；详情复用 `dish-detail` |
| D-07 | 375 道合格数据须先过 Gate 1-dev 才用于开发/内测；正式 Gate 1a 保持 500～800 道和 50 道抽检 |
| D-08 | 主包只放轻索引，完整菜谱放云端 `recipes`；离线分包仅是需另行验证的候选 |
| D-09 | 内测入口默认微信客服；微信号/二维码另做合规复核；不采用审核期云端显隐开关 |

决策已签不代表功能已实现，也不代表任何 Gate 已通过。

## 3. Skill 路由

先用 `using-agent-skills` 判断阶段，再加载当前任务所需 Skill。项目职责 Skill 位于 `F:/skillhub/skills/`，仅服务 what2eat：

| 任务 | 项目职责 Skill | 配套通用/官方 Skill |
|---|---|---|
| 调度、拆分、Gate 与回执 | `orchestrator-pipeline` | `planning-and-task-breakdown`、`context-engineering` |
| 菜谱 ETL、同义词、分区、教学字段 | `recipe-data-etl` | `test-driven-development`、`source-driven-development` |
| 小程序页面、清单、推荐与云接入 | `wxapp-dev-guard` | `incremental-implementation`；客户端先执行 `modern-web-guidance`；多文件 UI 再用 `frontend-ui-engineering` |
| 个人虚拟支付与发货 | `xpay-person-integrator` | `personal-virtual-payment`、`source-driven-development`、`security-and-hardening` |
| 单测、页面、运行时与证据 | `wxapp-qa-automator` | `test-driven-development`；失败后使用 `debugging-and-error-recovery` |
| 合规、许可证与提审终审 | `compliance-auditor` | `code-review-and-quality` |

CloudBase 任务调用 `cloudbase`，完整读取 `F:/skillhub/skills/cloudbase/references/miniprogram-development/SKILL.md`，再按任务读取 auth、文档数据库或云函数子文档。接口设计使用 `api-and-interface-design`；文档决策使用 `documentation-and-adrs`；发布准备使用 `shipping-and-launch`。

浏览器或通用 Web 测试只验证其自身环境，微信运行时结论必须来自微信开发者工具或真机。

## 4. 任务与 Gate 流程

1. 从总控单选择已授权任务，确认依赖、可写路径、验收和停止条件。
2. 读取 `pipeline_state.json`；状态与现场不一致时先修正文档记录，不沿用旧快照。
3. 每轮只完成一个可验证的薄切片，先准备失败测试或明确检查，再实施。
4. 运行该切片的测试、静态检查或真实运行时验证，保存命令、退出码和证据。
5. 更新总控单、状态文件和指定回执；用户最终验收栏只能由用户勾选。

前置 Gate 未通过时，仅执行总控单允许的独立任务。Stage 提示词和扩展文档的存在不构成越级施工授权。

## 5. 路径与修改边界

- `workspace/`：生产工程与提审源码。
- `prompts/temps/`：第三方只读来源；ETL 可读取，业务复用须符合许可证。
- `prompts/chat/`：调度提示词与执行回执。
- `prompts/dev_piplines/`：总控单与扩展需求。
- `test/qa/`：新增测试；`test/runtime/`：隔离运行时工程；`test/artifacts/`：报告与证据；`test/tmp/`：临时内容。
- `workspace/scripts/etl/tests/` 和 `workspace/scripts/qa/`：保留历史位置，由根 `test/qa/run_all.mjs` 统一调用。

只修改任务卡授权的文件。生产合规扫描只覆盖 `workspace/` 实际提审源码与配置。保留 MIT LICENSE 和第三方许可归账信息；`AGENTS.md` 必须留在 `packOptions.ignore` 中。

## 6. 合规与工程红线

1. 仅复用 MIT、Unlicense、Apache-2.0、CC0；无 LICENSE 或 AGPL 源码不得进入工程。
2. 生产 V1 使用本地规则，不接前台 AI 对话/生成；UI 与商品文案使用「智能筛选」「本地搭配」。
3. 不跳 B 站、抖音、小红书或外部视频站，不接霸王餐高佣 CPS。
4. 不使用 `<web-view>` 组件、业务域名、`getPhoneNumber`；用户体系只用微信云开发 OPENID。
5. 不保留 picsum、下厨房/豆果图片、外站图链或整段商业文案；AI 配图须依法添加显式和元数据标识。
6. 广告仅 Banner/激励视频；支付金额全程为分，iOS 微信必须 ≥8.0.68，发货以 `wx_order_id` 幂等。
7. 主包 `<=1.8 MB`；轻索引目标 `<=60 KB`；完整菜谱和大图不进入主包。
8. 列表每次渲染 20～30 条轻索引，单次 `setData` 项目预算 `<256 KB`；`wx:for` 明确 `wx:key`，避免滚动回调高频 `setData`。
9. 复制、日历、位置和订阅授权仅由用户明确动作触发，并与实际隐私声明一致。
10. 未就绪支付使用版本内静态 `ENABLE_XPAY=false`；功能展示与提审代码保持一致。

## 7. 数据与性能契约摘要

- 菜谱使用稳定 `recipeId` 和 `eatMode`；教学字段包括 `prepSteps`、`cookSteps.text/heatLevel/durationMin`、`cookwareHint`、`pitfallTips`。无法可靠抽取时保留原文和异常，不编造字段。
- 食材至少包含 `name/normName/amount/unit/aisle`。先归一同义词与 `g/克`、`ml/毫升` 别名，原名保留展示。
- 三层合并：同一归一单位求和；模糊量与确定用量分别保留；异单位分组拼接。个/只/瓣/根/片/块不跨单位混加，斤/两不默认跨算，禁止产生 `NaN` 或硬编码密度换算。
- 清单保留稳定 recipeIds 和菜名，颜色仅作辅助。复制仅包含未标记“家里已有”的待买项。
- 未命中分区可显示在“主食其他”，同时必须进入未知分区待核表。
- ETL 同一输入必须产生同一输出，并报告重复、空步骤、异常单位、未知分区、外部图链和教学字段覆盖。
- 菜谱文本原创度由人工抽检，脚本只能导出样本和疑似风险。
- 完整详情使用云端缓存时须定义缓存键、7 天有效期、版本失效与断网行为。

## 8. 支付、提醒与云安全摘要

- 后端使用 Node.js 云函数和微信云数据库。
- 道具直购 `short_series_goods`，探针道具 `pro_unlock_99`，价格 99 分，`env=0`。
- `xpay_create_order` 生成唯一 outTradeNo、signData、AppKey paySig 与 sessionKey signature。
- `xpay_deliver_notify` 解析并验签 XML，以 `wx_order_id` 幂等；成功返回指定 ErrCode=0 XML。
- `xpay_query_fallback` 每 5 分钟检查 PENDING 并调用 `query_order` 补发货；客户端 success 不是发货依据。
- 同一推送重复 3 次只能发货 1 次，签名用例必须全部通过。
- 买菜提醒复用一次性订阅消息，并按总控单复核 `wx.addPhoneCalendar`；订阅记录发送状态和有限重试，日历 API 与隐私声明在实现前按官方文档复核。
- 私房菜、清单、签到和订单的云端写身份从 `cloud.getWXContext().OPENID` 获取；公共菜谱库不开放前端直写。
- 正式 AdUnitID 仅在累计 UV ≥100 后由人工开通并配置。

## 9. 测试与完成定义

当前统一入口：

```bash
node test/qa/run_all.mjs --scope=fast
node test/qa/run_all.mjs --scope=all
python -m unittest discover -s workspace/scripts/etl/tests -v
```

- 退出码固定 `0=PASS`、`1=FAIL`、`2=BLOCKED`、`3=PARTIAL`；空套件、SKIP 和 warning 按 SOP 如实判级。
- 新功能先补失败测试，至少包含一个边界或异常用例；不得 Mock 被测纯函数本身。
- 保留既有 ETL 用例；当前基线为 104 个；断言、ETL 用例、检查和工具运行分别计数。
- 文件存在、静态阅读或 import 成功不能代替可运行验证。文档/配置任务至少执行 JSON、路径、引用和 Git 检查；运行时任务必须有真实工具或真机证据。
- 完整工程在新 AppID 与新 EnvID 确认前保持阻塞；隔离 spike 结果不能代替完整工程验收。

回执写入调度指定的 `prompts/chat/feedback/`，包含任务 ID、实际 Skill、改动文件、命令与退出码、测试/编译/包体/合规证据、未测项、遗留风险、下一 Gate，以及提交、推送、部署、云端写入和真实支付的实际发生情况。

## 10. Git、秘密与外部操作

- 本地分支/提交只在用户批准范围内执行；默认不提交、不推送、不改远端。
- 不使用 `git clean`、`reset --hard`、强推或删除未知文件来清除障碍。
- 上传、部署、真实支付、提交审核、广告启用和云端写入分别需要明确授权。
- 未经明确指令，不修改 `project.config.json` 的 AppID 或核心编译配置。
- 不读取或复制 `.env`、私钥等秘密文件；AppKey、sessionKey 等只放受控环境变量，不进入前端、仓库、日志、测试快照、报告或会话。
- 出现红线命中、测试失败、缺失参数或无法验证时，停止当前切片并报告实际状态。
