# 源 B（recipe-miniprogram SQLite）抽检样本

> 只读抽检。脚本不判断原创度，`riskFlags` 仅为疑似风险，需人工逐条裁定。
> 图片只记录类型，不保留原始地址；样本不用于线上展示。

- 源：`recipe-miniprogram:server/data/recipe.sqlite`
- 样本数：8
- 全库菜谱：10000；配料关系：96908；步骤：66609
- `amount='适量'` 占比：84.04%

## 样本清单

| 源ID | 菜名 | 抽检理由 | 难度 | 耗时(分) | 配料 | 步骤 | 图片类型 | 疑似风险 |
|---|---|---|---|---|---|---|---|---|
| 5045 | 香干烤娃娃菜 | high-view | 4 | 56 | 10 | 7 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |
| 2877 | 金针菇烧黄瓜 | high-view | 2 | 30 | 10 | 7 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, alcohol_keyword, uniform_structure |
| 1131 | 清淡空心菜 | high-favorite | 2 | 7 | 10 | 6 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |
| 4053 | 孜然烤娃娃菜 | high-favorite | 4 | 43 | 9 | 7 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |
| 36 | 西兰花炒黄瓜 | quick | 1 | 5 | 10 | 7 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |
| 94 | 秘制爽口拌腊肉 | quick | 1 | 5 | 10 | 6 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |
| 83 | 荸荠卤鱿鱼 | slow | 3 | 120 | 10 | 7 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, alcohol_keyword, uniform_structure |
| 1145 | 农家浓香鱿鱼 | slow | 1 | 120 | 9 | 6 | local-bundled-asset | placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure |

## 5045 · 香干烤娃娃菜

- 抽检理由：high-view
- 菜系/口味/做法：浙菜 / 咸鲜 / 烤
- 难度/备料/烹饪/份数/热量：4 / 13 分 / 56 分 / 2 人 / 100 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 香干烤娃娃菜是深受欢迎的浙菜代表菜之一，以咸鲜口味为主，采用烤制而成，操作简单，非常适合家庭日常制作。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 娃娃菜 | 400克 |  | 是 | 蔬菜 |
| 香干 | 适量 |  | 是 | 豆制品 |
| 盐 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 蚝油 | 适量 |  | 否 | 调料 |
| 白胡椒粉 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 娃娃菜切瓣，用厨房纸吸干水分，表面划几刀便于入味。
2. 调腌料：盐、生抽、蚝油、白胡椒粉加蒜末混合，均匀涂抹在食材上，腌制1小时以上。
3. 烤箱200度预热10分钟，烤盘铺锡纸刷油。
4. 放入娃娃菜，200度烤20分钟。
5. 取出翻面刷一层腌料汁，再烤15分钟至表面焦香。
6. 最后5分钟放入香干一起烤制。
7. 取出稍晾装盘。

小贴士：

> 调料用量可根据个人口味适当增减。
焯水时加几滴油和少许盐，可以保持翠绿色泽。

## 2877 · 金针菇烧黄瓜

- 抽检理由：high-view
- 菜系/口味/做法：粤菜 / 咸鲜 / 烧
- 难度/备料/烹饪/份数/热量：2 / 15 分 / 30 分 / 3 人 / 69 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, alcohol_keyword, uniform_structure

描述：

> 金针菇烧黄瓜是深受欢迎的粤菜代表菜之一，咸鲜适口，做法以烧为主，色香味俱全，是餐桌上的常客。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 黄瓜 | 300克 |  | 是 | 蔬菜 |
| 金针菇 | 100克 |  | 是 | 菌菇 |
| 盐 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 蚝油 | 适量 |  | 否 | 调料 |
| 白胡椒粉 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 黄瓜切条，焯水后沥干。
2. 锅留底油，下葱姜蒜和八角炒香。
3. 下盐炒出红油。
4. 放入黄瓜，烹料酒，加生抽、蚝油。
5. 加热水没过食材，放入金针菇，大火烧开转中火烧15-20分钟。
6. 大火收汁至汤汁红亮浓稠。
7. 撒葱段翻匀出锅。

小贴士：

> 烧制过程中注意火候，避免过老影响口感。
调料用量可根据个人口味适当增减。

## 1131 · 清淡空心菜

- 抽检理由：high-favorite
- 菜系/口味/做法：家常菜 / 清淡 / 拌
- 难度/备料/烹饪/份数/热量：2 / 19 分 / 7 分 / 4 人 / 57 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 清淡空心菜是深受欢迎的家常菜代表菜之一，口味清淡，拌制的做法最大程度保留了食材的鲜美，下饭神器，学会这道菜家人都夸你。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 空心菜 | 300克 |  | 是 | 蔬菜 |
| 玉米粒 | 150克 |  | 是 | 蔬菜 |
| 盐 | 适量 |  | 否 | 调料 |
| 香油 | 适量 |  | 否 | 调料 |
| 葱花 | 适量 |  | 否 | 调料 |
| 姜丝 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 空心菜切段，焯水30秒后过凉水，挤干水分。
2. 玉米粒切好一同放入大碗中。
3. 调料汁：盐、香油、葱花、姜丝混合，加蒜末拌匀。
4. 将料汁倒入碗中，戴手套抓拌均匀。
5. 淋香油，撒白芝麻和香菜。
6. 冷藏10分钟后食用更入味。

小贴士：

> 焯水时加几滴油和少许盐，可以保持翠绿色泽。
出锅前尝一下咸淡再做调整。
拌制过程中注意火候，避免过老影响口感。

## 4053 · 孜然烤娃娃菜

- 抽检理由：high-favorite
- 菜系/口味/做法：浙菜 / 咸鲜 / 烤
- 难度/备料/烹饪/份数/热量：4 / 12 分 / 43 分 / 1 人 / 159 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 孜然烤娃娃菜是一道经典的浙菜，口味咸鲜，烤制的做法最大程度保留了食材的鲜美，下饭神器，学会这道菜家人都夸你。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 娃娃菜 | 300克 |  | 是 | 蔬菜 |
| 盐 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 蚝油 | 适量 |  | 否 | 调料 |
| 白胡椒粉 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 娃娃菜切瓣，用厨房纸吸干水分，表面划几刀便于入味。
2. 调腌料：盐、生抽、蚝油、白胡椒粉加蒜末混合，均匀涂抹在食材上，腌制1小时以上。
3. 烤箱200度预热10分钟，烤盘铺锡纸刷油。
4. 放入娃娃菜，200度烤20分钟。
5. 取出翻面刷一层腌料汁，再烤15分钟至表面焦香。
6. 出炉前撒孜然粉和白芝麻。
7. 取出稍晾装盘。

小贴士：

> 大火快炒能锁住食材水分，保持嫩滑口感。
烤制过程中注意火候，避免过老影响口感。

## 36 · 西兰花炒黄瓜

- 抽检理由：quick
- 菜系/口味/做法：川菜 / 香辣 / 炒
- 难度/备料/烹饪/份数/热量：1 / 10 分 / 5 分 / 3 人 / 89 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 西兰花炒黄瓜是一道经典的川菜，以香辣口味为主，采用炒制而成，营养均衡，老少皆宜。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 西兰花 | 400克 |  | 是 | 蔬菜 |
| 黄瓜 | 适量 |  | 是 | 蔬菜 |
| 干辣椒 | 适量 |  | 否 | 调料 |
| 辣椒酱 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 白糖 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 西兰花洗净切小朵，黄瓜洗净切好备用。
2. 调一个碗汁：将干辣椒、辣椒酱、生抽混合备用。
3. 热锅倒油，油温五成热时下葱姜蒜爆香。
4. 下西兰花大火快速翻炒断生。
5. 加入黄瓜继续翻炒2分钟。
6. 调入干辣椒、辣椒酱、生抽，翻炒均匀入味。
7. 大火收汁，出锅装盘即可。

小贴士：

> 西兰花尽量选择新鲜的，口感更佳。
调料用量可根据个人口味适当增减。
大火快炒能锁住食材水分，保持嫩滑口感。

## 94 · 秘制爽口拌腊肉

- 抽检理由：quick
- 菜系/口味/做法：家常菜 / 清淡 / 拌
- 难度/备料/烹饪/份数/热量：1 / 19 分 / 5 分 / 3 人 / 551 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 秘制爽口拌腊肉是深受欢迎的家常菜代表菜之一，以清淡口味为主，采用拌制而成，下饭神器，学会这道菜家人都夸你。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 腊肉 | 300克 |  | 是 | 肉类 |
| 红枣 | 150克 |  | 是 | 干货 |
| 盐 | 适量 |  | 否 | 调料 |
| 香油 | 适量 |  | 否 | 调料 |
| 葱花 | 适量 |  | 否 | 调料 |
| 姜丝 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 腊肉切片，煮熟后放凉切好。
2. 红枣切好一同放入大碗中。
3. 调料汁：盐、香油、葱花、姜丝混合，加蒜末拌匀。
4. 将料汁倒入碗中，戴手套抓拌均匀。
5. 淋香油，撒白芝麻和香菜。
6. 冷藏10分钟后食用更入味。

小贴士：

> 腊肉尽量选择新鲜的，口感更佳。
拌制过程中注意火候，避免过老影响口感。
大火快炒能锁住食材水分，保持嫩滑口感。

## 83 · 荸荠卤鱿鱼

- 抽检理由：slow
- 菜系/口味/做法：粤菜 / 咸鲜 / 卤
- 难度/备料/烹饪/份数/热量：3 / 9 分 / 120 分 / 1 人 / 412 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, alcohol_keyword, uniform_structure

描述：

> 荸荠卤鱿鱼是深受欢迎的粤菜代表菜之一，咸鲜适口，做法以卤为主，操作简单，非常适合家庭日常制作。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 鱿鱼 | 350克 |  | 是 | 海鲜 |
| 荸荠 | 150克 |  | 是 | 蔬菜 |
| 盐 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 蚝油 | 适量 |  | 否 | 调料 |
| 白胡椒粉 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 鱿鱼切花，冷水下锅焯水，加料酒姜片去腥。
2. 准备卤料包：八角、桂皮、香叶、花椒、草果装入纱布袋。
3. 锅中加水，放入卤料包和盐、生抽、蚝油，大火煮开。
4. 放入鱿鱼，转小火卤制40-60分钟。
5. 关火后浸泡1小时以上（隔夜更入味）。
6. 捞出切件装盘，淋少许卤汁。
7. 卤水过滤后冷冻保存，可反复使用。

小贴士：

> 鱿鱼尽量选择新鲜的，口感更佳。
调料用量可根据个人口味适当增减。
烹饪海鲜加姜和料酒可有效去腥。

## 1145 · 农家浓香鱿鱼

- 抽检理由：slow
- 菜系/口味/做法：闽菜 / 咸鲜 / 汤
- 难度/备料/烹饪/份数/热量：1 / 6 分 / 120 分 / 1 人 / 372 大卡
- 图片类型：local-bundled-asset
- 疑似风险：placeholder_step_image, bundled_asset_cover, template_description, vague_amounts_dominant, repeated_step_text, uniform_structure

描述：

> 农家浓香鱿鱼是一道经典的闽菜，口味咸鲜，汤制的做法最大程度保留了食材的鲜美，下饭神器，学会这道菜家人都夸你。

配料：

| 名称 | 用量原文 | 单位 | 主料 | 源分类 |
|---|---|---|---|---|
| 鱿鱼 | 350克 |  | 是 | 海鲜 |
| 盐 | 适量 |  | 否 | 调料 |
| 生抽 | 适量 |  | 否 | 调料 |
| 蚝油 | 适量 |  | 否 | 调料 |
| 白胡椒粉 | 适量 |  | 否 | 调料 |
| 葱 | 适量 |  | 否 | 调料 |
| 姜 | 适量 |  | 否 | 调料 |
| 蒜 | 适量 |  | 否 | 调料 |
| 食用油 | 适量 |  | 否 | 调料 |

步骤：

1. 鱿鱼切花，焯水去血沫。
2. 砂锅加足量清水，放入鱿鱼和姜片。
3. 大火烧开后撇净浮沫，转小火慢炖。
4. 保持微沸状态炖40分钟至汤色浓白。
5. 加盐、生抽调味。
6. 出锅前撒葱花或香菜提鲜。

小贴士：

> 调料用量可根据个人口味适当增减。
大火快炒能锁住食材水分，保持嫩滑口感。
汤制过程中注意火候，避免过老影响口感。
