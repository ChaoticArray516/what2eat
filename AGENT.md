# AGENT — 「今天吃什么」生产工程规则

本文件位于 `workspace/`。项目根目录是 `F:/takushoku/projs/what2eat/`；下文未特别说明的路径均相对项目根目录。

## 1. 开工必读与权威顺序

每次接到任务，先读取：

1. `prompts/ai.md`：七条红线、架构、Schema、云函数与 Stage 0～5 主依据。
2. `prompts/code_artifact.md`：MVP、个人主体边界、变现与验收口径。
3. `prompts/dev_piplines/to-do-list.md`：当前事实状态、授权任务、Gate 和待裁决项。
4. `prompts/chat/00_orchestrator.md`：Skill 路由、派工和回执规则。
5. 当前阶段对应的 `prompts/chat/01～06` 提示词。

发生冲突时停止并上报，不静默改口径。`ai.md` 优先于产品原稿；最新官方 API 文档用于校正 API 形态，但不能放宽项目红线。

## 2. Skill 调用契约

先用 `using-agent-skills` 判断开发阶段，再只加载当前任务所需 Skill。

| 任务 | 必须调用/读取 |
|---|---|
| 调度与拆分 | `using-agent-skills`、`planning-and-task-breakdown`、`context-engineering` |
| 多文件实施 | `incremental-implementation`、`source-driven-development` |
| 客户端 JS/WXML/WXSS/UI | 先执行 `modern-web-guidance`；多文件 UI 再用 `frontend-ui-engineering` |
| CloudBase/微信小程序 | 调用 `cloudbase`，完整读取 `F:/skillhub/skills/cloudbase/references/miniprogram-development/SKILL.md`；按任务读取 auth、文档数据库、云函数子文档 |
| ETL、核心逻辑、支付测试 | `test-driven-development` |
| 接口设计 | `api-and-interface-design` |
| 个人虚拟支付 | `personal-virtual-payment`、`source-driven-development`、`security-and-hardening` |
| 代码审查/故障 | `code-review-and-quality`；失败后使用 `debugging-and-error-recovery` |
| 文档决策/本地版本 | `documentation-and-adrs`、`git-workflow-and-versioning` |
| 创建项目 Skill | `skill-creator`、`writing-for-agents` |
| 发布准备 | `shipping-and-launch`，不替代微信后台人工操作 |

当前 Built-in 组仅有 `check-kimi-code-docs`、`update-config`、`write-goal`：分别只用于 Kimi Code 产品问答、经批准修改 Kimi Code 配置、编写 `/goal`，不是小程序开发能力。

`orchestrator-pipeline`、`recipe-data-etl`、`wxapp-dev-guard`、`xpay-person-integrator`、`wxapp-qa-automator`、`compliance-auditor` 目前以提示词内联约束执行，正式全局 Skill 尚未创建。不得写成已安装。

ADK/Genkit/Gemini CLI/Antigravity 仅是可选本地研发工具。本轮使用 Kimi 原生子智能体；浏览器测试、通用 Web 测试和 AI API Skill 不能替代微信开发者工具、真机或项目合规要求。

## 3. 路径与修改边界

- `workspace/`：唯一生产工程与提审源码。
- `prompts/temps/`：第三方只读来源。ETL 读取，业务代码复用按许可证执行；不得在其中写业务代码。
- `prompts/chat/`：调度提示词与执行回执，不进入提审包。
- `prompts/dev_piplines/`：总控单与阶段文档，不进入提审包。
- 生产合规扫描只覆盖 `workspace/` 实际源码与配置；第三方源仓和研究文档不算生产页面，但也不得被打包。
- 只修改任务卡授权的文件。跨范围依赖先报告调度，不顺手重构。
- 保留 `WhatToEat` 的 MIT LICENSE 和第三方许可归账信息。

## 4. 七条一票否决红线

1. 仅复用 MIT、Unlicense、Apache-2.0、CC0；无 LICENSE 或 AGPL 源码不得进入工程。
2. 生产 V1 不接前台 AI 对话/生成；UI 与商品文案使用「智能筛选」「本地搭配」，不得出现「AI 生成」「AI 推荐」「AI 对话」。
3. 不跳 B 站、抖音、小红书或外部视频站，不接霸王餐高佣 CPS。
4. 不使用 `web-view`、业务域名、`getPhoneNumber`；用户体系只用微信云开发 OPENID。
5. 不保留 `picsum.photos`、下厨房/豆果图片、外站图链或整段商业文案；AI 配图若使用，必须有显式与元数据隐式标识。
6. 广告仅 Banner/激励视频；支付金额全程为分，iOS 微信必须 ≥8.0.68，发货以 `wx_order_id` 幂等。
7. 主包 `<=1.8 MB`；菜谱 JSON 与大图不进入主包。

## 5. 工程与阶段纪律

- 原骨架是原生 JavaScript/WXML/WXSS + Skyline + glass-easel，无 npm/构建基线。任何 npm 或组件库引入都要最小化并记录包体变化。
- vant 只有在独立 spike 中验证 card、stepper、checkbox 的布局、样式与事件后，才可提交 D-01 供用户裁决；spike 通过不等于获准全量迁移。
- 前置 Gate 未通过时，只做当前阶段明确授权的可独立任务。Stage 2 以后提示词的存在不是施工授权。
- 新 AppID、EnvID 未到位前，不上传、不部署、不写入云环境。原作者 AppID 只能作为待替换基线登记。
- D-01～D-05 未由用户裁决前，不替用户签字。
- 采用薄切片：每个切片都有运行验证，再进入下一切片；不堆积大批未验证改动。

## 6. 数据契约摘要

- 公共清洗菜谱使用 `recipes`；原骨架 `dishes` 是否保留为用户个人菜谱由 D-02 决定。
- 食材字段至少包含 `name`、`normName`、`amount`、`unit`、`aisle`。
- 清单按 `normName` 合并，按 `aisle` 分组；同单位相加，异单位拼接；“适量”等不可可靠缩放量保留原文。
- `shopping_lists` 与支付订单必须按 OPENID 隔离。
- ETL 同一输入必须产生同一输出；报告重复、空步骤、异常单位、未知分区和外部图链。
- 菜谱文本原创度由人工抽检，脚本只能导出样本和疑似风险，不能代签。

## 7. 支付与广告契约摘要

- 道具直购 `short_series_goods`，探针道具建议 `pro_unlock_99`，价格 99 分，`env=0`。
- `xpay_create_order` 生成唯一 outTradeNo、signData、AppKey paySig 与 sessionKey signature。
- `xpay_deliver_notify` 解析并验签 XML，以 `wx_order_id` 幂等；成功返回指定 ErrCode=0 XML。
- `xpay_query_fallback` 每 5 分钟检查 PENDING 订单并调用 `query_order` 补发货。
- 客户端 success 回调不是发货依据；平台推送与查单才是。
- AppKey、sessionKey 等只放受控环境变量，不进入前端、仓库、日志、测试快照、报告或会话。
- 同一推送重复 3 次只能发货 1 次；签名用例必须全部通过。
- 正式 AdUnitID 仅在累计 UV ≥100 后由人工开通并配置；禁止插屏广告。

## 8. Git、秘密与外部操作

- 本地分支/提交只有在用户批准的任务范围内执行；默认不提交、不推送、不改远端。
- 不使用 `git clean`、`reset --hard`、强推或删除未知文件来清除障碍。
- 不上传、不部署、不执行真实支付、不提交审核、不启用广告，除非用户另行明确授权。
- 不读取或复制 `.env`、私钥等秘密文件；发现秘密误入产物时停止并报告。

## 9. 完成定义与回执

每个任务必须实际运行可用的编译、测试或业务脚本。文件存在、import 成功、静态阅读都不能代替运行。

回执写入调度指定的 `prompts/chat/feedback/` 文件，包含：

1. 授权任务 ID 与完成状态。
2. 实际调用/读取的 Skill、子文档及路径。
3. 改动文件与改动目的。
4. 实际执行的命令、退出码和关键输出。
5. 编译/测试/包体/合规证据；未运行项标“待测”及原因。
6. 遗留风险、外部依赖和建议的下一 Gate。
7. 明确声明是否发生提交、推送、部署、云端写入或真实支付。

出现越权要求、红线命中、测试失败、缺失密钥/参数或无法验证时停止当前切片并报告，不降低验收标准。
