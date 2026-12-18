# 菜谱数据评审 — DEV-1-14/15 前置

> 范围：HowToCook 固定 commit `58c1b9a` 与源 B 既有抽检产物；只读第三方来源，不写云、不补抽。
> 基线：2026-12-14 实跑 `python -m unittest discover -s workspace/scripts/etl/tests -v`，91/91，0 skip，exit 0。

## 1. 当前结论

- HowToCook 保持 375 输入、374 道可用、1 个模板、3,621 条配料、3,553 个步骤；结构解析成功不等于采购用量或教学字段完整。
- 本轮仅新增可追溯的教学结构和窄规则修复；所有无法可靠判断的用量、火候、时长、锅具与提示继续保留原文及异常。
- 源 B 建议暂缓补抽：84.04% 配料为模糊用量，66,609 个步骤只有 3,427 种文本，描述与步骤模板化明显，66,609 张步骤图全部为 picsum。是否用于正式 500～800 道扩容仍由人工内容评审计定，本轮不执行 DEV-1-04。

## 2. 652 条无名量互斥分类

分类按下列优先级只计入一次：清单补齐 → 枚举 → 比例 → 公式 → 散文抢救 → 其他源文缺量。

| 分类 | 条数 | 处置 |
|---|---:|---|
| `fromIngredientsList` 清单补齐且仍无量 | 427 | 保留名称、来源和“用量待核”语义，不自动补量 |
| `fromEnumeration` 枚举且无量 | 23 | 保留枚举项，不把枚举名称当数值 |
| `ratioAmount` 比例量 | 3 | 保留比例 note，不转成确定克重 |
| `formulaAmount` 公式量 | 85 | 保留公式 note，不用假设份数求值 |
| `salvagedFromProse` 散文抢救且无量 | 2 | 保留主料与散文 note，不根据描述猜量 |
| 其他源文缺量 | 112 | 保留 `amount=null`、原文和异常，后续人工核对 |
| **合计** | **652** | 与 `howtocook_parse_report.json#quality.ingredientsWithoutAmount` 一致 |

补充口径：清单补齐总量为 442，其中 427 条仍为无名量，15 条在源清单中带有可解析用量；442 与 652 不是可直接相加的独立问题数。枚举总量 126、公式量 85、散文抢救 20 也都是各自全集口径，上表只统计其中 `amount=null` 的互斥子集。

## 3. 68 条未解析行逐条归类

以下分类用于人工评审，不改变原始异常码；完整原文仍在 `howtocook_anomalies.json`，均带 `sourceLine`。

### 3.1 标题、工具或操作注记（19）

- `dishes/aquatic/红烧鱼头.md:11` 刀具准备注记
- `dishes/aquatic/红烧鱼头.md:16` 鱼头品类注记
- `dishes/dessert/龟苓膏/龟苓膏.md:20` 搅拌工具
- `dishes/drink/奇异果菠菜特调/奇异果菠菜特调.md:11` 原料标题
- `dishes/drink/奇异果菠菜特调/奇异果菠菜特调.md:17` 工具标题
- `dishes/drink/柠檬水/柠檬水.md:13` 原料标题
- `dishes/drink/柠檬水/柠檬水.md:17` 工具标题
- `dishes/drink/百香果橙子特调/百香果橙子特调.md:15` 原料标题
- `dishes/drink/百香果橙子特调/百香果橙子特调.md:23` 工具标题
- `dishes/drink/耙耙柑茶/耙耙柑茶.md:13` 原料标题
- `dishes/drink/耙耙柑茶/耙耙柑茶.md:18` 工具标题
- `dishes/meat_dish/奶酪培根通心粉/奶酪培根通心粉.md:16` 肉类标题
- `dishes/meat_dish/宫保鸡丁/宫保鸡丁.md:56` 可选配料标题
- `dishes/meat_dish/桂林十八酿/桂林十八酿.md:17` 原则注记
- `dishes/meat_dish/红烧肉/南派红烧肉.md:11` 刀具注记
- `dishes/meat_dish/红烧肉/简易红烧肉.md:15` 刀具注记
- `dishes/staple/微波炉腊肠煲仔饭/微波炉腊肠煲仔饭.md:13` 工具标题
- `dishes/staple/微波炉腊肠煲仔饭/微波炉腊肠煲仔饭.md:17` 原料标题
- `dishes/vegetable_dish/白灼菜心/白灼菜心.md:24` 操作注记

### 3.2 公式、条件或参考量（21）

- `dishes/breakfast/吐司果酱.md:18` 涂抹参考量
- `dishes/breakfast/水煮玉米.md:22` 按口味可选糖
- `dishes/breakfast/溏心蛋.md:19` 按深度描述的冷水量
- `dishes/breakfast/燕麦鸡蛋饼.md:14` 条件添加蔬菜
- `dishes/dessert/奥利奥冰淇淋/奥利奥冰淇淋.md:14` 容器容量与设备注记
- `dishes/meat_dish/意式烤鸡.md:21` 人均区间用量
- `dishes/semi-finished/牛油火锅底料.md:25` 条件公式
- `dishes/soup/米粥.md:18` 水米体积倍率
- `dishes/soup/米粥.md:19` 碗容量参考
- `dishes/soup/米粥.md:20` 加热时间公式
- `dishes/soup/米粥.md:21` 食用时间公式
- `dishes/soup/米粥.md:23` 冷藏时间公式
- `dishes/staple/汤面.md:23` 体积参考量
- `dishes/staple/汤面.md:24` 可忽略体积注记
- `dishes/staple/炒河粉.md:24` 条件配料公式
- `dishes/staple/炒河粉.md:25` 肉与淀粉比例
- `dishes/staple/炸酱面.md:25` 面条类型条件量
- `dishes/staple/煮泡面加蛋.md:17` 食用饱腹描述
- `dishes/staple/螺蛳粉.md:32` 一包一人一餐经验量
- `dishes/staple/酸辣蕨根粉.md:27` 条件加盐量
- `dishes/staple/酸辣蕨根粉.md:28` 条件加糖量

### 3.3 多食材、替代品或枚举（15）

- `dishes/breakfast/太阳蛋.md:14` 微波炉类型说明，同一源行重复报告 2 次
- `dishes/breakfast/太阳蛋.md:14` 同上，保留重复事实，不去重计数
- `dishes/breakfast/意式香肠北非蛋.md:29` 肉类替代与区间量
- `dishes/dessert/戚风蛋糕/戚风蛋糕.md:25` 可选柠檬汁或白醋
- `dishes/meat_dish/枝竹羊腩煲/枝竹羊腩煲.md:29` 可选配菜枚举
- `dishes/meat_dish/红烧肉/简易红烧肉.md:17` 辅料枚举
- `dishes/meat_dish/西红柿土豆炖牛肉/西红柿土豆炖牛肉.md:43` 西红柿大小与数量描述
- `dishes/staple/汤面.md:11` 面食材料枚举
- `dishes/staple/汤面.md:13` 肉类枚举
- `dishes/staple/汤面.md:14` 蛋类枚举
- `dishes/staple/汤面.md:15` 豆制品枚举
- `dishes/staple/汤面.md:17` 蔬菜枚举
- `dishes/staple/河南蒸面条/河南蒸面条.md:21` 油与厨具混行
- `dishes/staple/蛋炒饭.md:21` 备选熟肉枚举
- `dishes/staple/麻辣减脂荞麦面.md:11` 调味料枚举

### 3.4 其他散文或缺量（13）

- `dishes/breakfast/水煮玉米.md:20` 以指节描述水量
- `dishes/condiment/蔗糖糖浆/蔗糖糖浆.md:18` 容器说明
- `dishes/dessert/魔芋蛋糕/魔芋蛋糕.md:19` 可选分蛋器
- `dishes/drink/可乐桶.md:14` 可口可乐无量
- `dishes/drink/可乐桶.md:27` 可口可乐 500 毫升待核
- `dishes/drink/海边落日/海边落日.md:41` 冰块模糊量
- `dishes/drink/百香果橙子特调/百香果橙子特调.md:28` 杯量散文
- `dishes/meat_dish/山西过油肉.md:40` 其他调料 20g 待拆核
- `dishes/semi-finished/速冻馄饨.md:23` 每人食用数量参考
- `dishes/staple/手工水饺.md:14` 盆尺寸说明
- `dishes/staple/汤面.md:12` 菜类材料散文
- `dishes/staple/汤面.md:21` 面类区间参考量
- `dishes/vegetable_dish/椒盐玉米/椒盐玉米.md:17` 吸油纸模糊量

处置：本轮不为上述 68 条新增宽泛拆分或猜测规则；若教学字段抽取能使用其中的明确风险提示，只复制到对应提示并保留原异常，不删除原记录。

## 4. 灰区与明确遗漏

| 项 | 当前事实 | 本轮处置 |
|---|---|---|
| `categoryName` 灰区 | 水煮鱼“蔬菜”、牛排“香料/配菜”、菌菇炖乳鸽“菌菇” | 保留 `categoryName=true`，不猜具体食材 |
| 血浆鸭“高度白酒” | `血浆鸭.md:38` 为“高度白酒 50ml + 水 150ml”；旧解析只保留水并把白酒量挂到 note | 先写真实源失败测试，再增加“高度白酒”窄例外，验证两种配料和各自用量 |

## 5. 教学字段抽取口径

- `recipeId` 复用既有稳定 `id`；`eatMode` 固定为 `home_cook`；旧 `steps` 全量保留。
- `prepSteps` 只接显式备菜章节或高置信切配/腌制等预处理；`cookSteps` 保留其余步骤，原顺序不变。
- `heatLevel` 只接唯一明确火候；`durationMin` 只接唯一明确时长。多火候、多段、条件或区间时长保留原文与异常，不取猜测值。
- `cookwareHint` 只接源文明确厨具；`pitfallTips` 只接明确注意/风险文本，剥离链接并排除 Issue/PR 模板尾部。
- 覆盖率按 374 道非模板菜谱逐项报告；步骤级火候/时长另列。任何字段低于 85% 都如实记为未达目标，不用平均值遮盖。
- 核心详情样本由 ETL 固定选样并导出，最终 Gate 1-dev 由用户验收，脚本不代签。

## 6. 源 B 人工裁决（2026-12-16）

- 用户在 Wave 13 会话端 H4 审批中选择“人工白名单补抽（推荐）”。原 DEV-1-04 按高频家常标签直接批量补抽不执行。
- 后续须先制定逐道白名单筛选与淘汰口径，再提交 DEV-1-04～11 实施计划；语义不合理、模板化严重、食材与步骤脱节或用量不可用的候选不得仅为凑数入库。
- 本次只记录来源裁决，没有新增菜谱或执行补抽。500～800 道正式库、`recipes_clean.json` 和 50 道人工抽检仍未完成，Gate 1a 保持未通过。
- 回执：`prompts/chat/feedback/wave13_source_b_review_receipt.md`。
