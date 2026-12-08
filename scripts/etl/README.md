# workspace/scripts/etl — 菜谱 ETL（DEV-1-01～03）

只读第三方源，产出可复跑的本地 JSON。**不写云库、不改 `app.json` / UI、不引后端依赖。**

## 解析策略：高置信结构化 + 完整异常披露

1. **只有「名称 + 数量/单位」关系明确的食材进入 `ingredients[]`。**
2. 多食材混行只在**逐项可靠拆分**时展开；否则整行进异常表（`ingredient_line_unparsed`，带原行 + `sourceLine`）。
3. 解释句、比例/条件/品牌/吃法说明、无法确认名称或数量的行，一律不产出配料，**不得静默丢弃**。
4. 厨具在所有路径（计算节、必备原料、补齐通道）复用同一词表过滤，命中记 `equipment_removed`。
5. 主料补齐只接受清晰的单食材 bullet 或可靠枚举；补入项逐条记 `main_ingredient_recovered`。
6. 液体（水/油/酒/汁/奶/醋/酱/汤/…) 不得使用「个/只/根…」等离散单位，命中记 `unit_name_mismatch`。
7. 人均量（`X/人`，含 `100ml-200ml/人` 区间写法）标 `perServing: true` 并计入 `perServingIngredients`。
8. 组标题（`必备/原料/炒料/腌料/小料/配菜…`）不产出配料；`蔬菜/香料/配菜/菌菇` 等灰区分类名保留并标 `categoryName: true`，交人工复核。
9. 包装量词（`一包/袋/盒/罐/瓶/听/卷`）与 emoji 从名称剥离，剥离出的原文进 `note`/片段。

## 运行

```bash
# 项目根目录
python workspace/scripts/etl/run_etl.py                 # HowToCook + SQLite 全部
python workspace/scripts/etl/run_etl.py --only howtocook
python workspace/scripts/etl/run_etl.py --only sqlite --sample-size 8
python -m unittest discover -s workspace/scripts/etl/tests -v
```

只依赖 Python 3 标准库（`json` / `sqlite3` / `pathlib` / `unittest`），无需 `pip install`。
路径可用环境变量覆盖：`W2E_HOWTOCOOK_DIR`、`W2E_SQLITE_PATH`、`W2E_QUALITY_REPORT`、
`W2E_ARTIFACTS_DIR`、`W2E_HOWTOCOOK_COMMIT`。

## 产物（全部写入 `workspace/artifacts/`）

| 文件 | 内容 |
|---|---|
| `howtocook_recipes.json` | 375 道解析结果（含模板 1 道，`isTemplate: true`） |
| `howtocook_file_map.json` | 每个输入 Markdown 路径 ↔ 输出 `id` / 菜名 / 状态 |
| `howtocook_anomalies.json` | 异常明细（按 code/path/detail 排序）与计数 |
| `howtocook_parse_report.json` | 覆盖统计、质量计数、分类分布 |
| `sqlite_schema.json` | 表/列/索引/行数、`integrity_check` |
| `sqlite_sample_recipes.json` | 8 道代表样本 + 疑似风险标记 |
| `sqlite_sample_recipes.md` | 同上，人工审阅版 |
| `sqlite_corpus_signals.json` | 全库重复度与模板化信号（用于原创度人工裁定） |

**不生成** `recipes_clean.json`——那是后续完整 ETL（DEV-1-05/10）的产物。

## 确定性

- 无时间戳、无随机数、无绝对路径；列表按固定键排序。
- 连续两次运行 8 个产物 SHA-256 完全一致（见回执）。
- `id = "htc_" + sha1(相对路径)[:12]`，同一输入同一 id；菜名重复不会导致 id 冲突。

## 本轮全量结果（Wave 3 processing cleanup）

375 个输入 Markdown，`failed=0`，`usable=374`，`template=1`：

| 指标 | 数值 |
|---|---|
| `ingredients` | 3621 |
| `steps` | 3553（0 空步骤） |
| `ingredientsWithoutAmount` | 652 |
| `nameOnlyIngredients` | 453 |
| `ingredientsFromList` | 442 |
| `perServingIngredients` | 46（与 `amountRaw` 含 `/人` 的记录一一对应） |
| `enumerationIngredients` | 126 |
| `ratioIngredients` | 3 |
| `salvagedIngredients` | 20 |
| `unparsedLines` / `unparsedRecipes` | 68 / 43 |
| `identityLostLines` | 2 |
| `equipment_removed` | 282 |
| `process_note_skipped` | 1 |
| `prose_block_skipped` | 6 |
| `categoryName` 灰区标记 | 4（蔬菜/香料/配菜/菌菇） |
| 外部图片链接 | 0（352 处图片、102 处外链已剥离） |

## 字段口径

| 输出字段 | 来源 | 可靠性 |
|---|---|---|
| `name` | 一级标题去掉“的做法” | 375/375 可解析 |
| `category` | 源目录映射（`CATEGORY_MAP`） | 375/375 命中；最终标签体系待 Gate 1a 裁决 |
| `cookTimeMin` | 前言中“全程/大约/预计 + 时长” | 363/375；12 道无时长文本，进异常 |
| `difficulty` | 星级 1-5 → 1-3（`DIFFICULTY_MAP`，原始星数存 `difficultyStars`） | 375/375 |
| `servingsBase` | “N 人 / N-M 人” | 161/375；缺失置 null 进异常，**不默认填 2** |
| `caloriesKcal` | “预估卡路里” | 直取原文 |
| `ingredients[]` | `## 计算` 列表；无列表时依次退回 Markdown 表格、`## 必备原料和工具`（过滤厨具，`ingredientSource` 标注） | 区间取**上界**（买菜宁多勿少），原文存 `amountRaw`；公式行 `amount=null` 且 `formulaAmount=true` |
| `steps[]` | `## 操作` 编号项；子条目与段落并入该步，`###` 小节名记入 `stepSections` | 3553 步，0 空步骤 |
| `images` | 恒为 `[]` | 352 处图片标记与 102 处外链已剥离，不下载 |

配料行的结构化规则（Wave 3 修复，均有回归测试）：

| 写法 | 处理 | 标记 |
|---|---|---|
| `豆角 300g * 2 人`、`… * 份数` | 剥离尾随倍数，`amount=300 g` | `scaledByServings: true`，`note: "×2 人"` |
| `盐量 = 兔肉斤数 * 2 克` | **不把系数当用量**：`amount=null`，公式存 `note` | `formulaAmount: true` |
| `清水 = 50g`、`葱 = 一根大葱` | 右侧是纯数量/数量+短名 → 采用为用量 | — |
| `1 汤匙 = 15ml` | 单位换算定义，不是配料 | `skipped_unit_conversion` |
| `鸭肉（半只,1 kg,…）` | 括号内逗号不拆分；外层无量时取括号内首个量 | `amountFromNote: true` |
| `大葱 2 根 1 根切段,1 根备用` | 加工注记（切段/备用/拍散）并入 `note`，不产生伪配料 | — |
| `西红柿 2～3 个`、`1/4 茶匙`、`2 1/2 茶匙`、`10 + 25 ml` | 全角波浪号、分数、加和归一 | — |
| `面粉 125g x 4= 500g`、`30 ℃ 温水` | ASCII `x N` 倍数、`℃` 前缀识别 | `note: "x 4"`、`note: "30°C"` |
| `2 片`、`1 kg`（无主体） | **不产出配料**，记异常，正文并入上一条 `note` | `ingredient_identity_lost` |
| `蚝油，5g 即可，和味精一个道理` | 只取 5 g，散文从句不产出配料 | 句首连词+数量后有文字即判散文 |
| `鱼 建议新手以一条…` | 保住主料“鱼”，`amount=null`，原文进 note | `salvagedFromProse` |
| `青椒、苦瓜、茄子…`（纯枚举） | 逐项产出 `amount=null` | `fromEnumeration` |
| `干木耳: 20g / 湿木耳: 120g` | 斜杠两侧都有量时拆成两条 | — |
| `酱油 : 醋 : 油泼辣子 = 3 : 2 : 2` | 三条 `amount=null` + 比例 note | `ratioAmount` |
| `## 计算` 量不足（<2 条带量或含比例） | 从 `## 必备原料和工具` 补名称（去厨具、去重复、去兜底句） | `fromIngredientsList` |
| `如果 *面条* 选择了*挂面*：150g` 等条件/长散文行 | 不产出配料 | `ingredient_line_unparsed`（含 `sourceLine` 与原行） |
| `计量说明：` / `备注：`（冒号后无正文）小节 | 整段排除；`注意：以下参数…` 这类带正文的单行说明只跳过该行，不吞后续 bullet | `prose_block_skipped`（含原行与 `sourceLine`） |
| `生姜 10g，磨碎` / `洋葱 1 个，切碎` / `青辣椒 2 根，切缝` | 逗号后的加工短语并入上一条 `note`，不产出配料 | — |
| `鸡蛋 1 个，去壳后约 50g` | 50 g 归属鸡蛋的 `note`，不成为独立用量 | — |
| `食用油 700ml，实际消耗量会少于此数值` | 散文说明并入 `note` | — |
| `藏红花 0.5g + 温牛奶 30ml` | 两侧都有名称+用量时拆成两条；括号内与纯加和不拆 | — |
| `面团（封锅口用）` | 无量且说明为封口/压重的工艺辅料，不产出配料 | `process_note_skipped` |
| `必备：东北米` / `炒料` / `小料` / `腌料` 等组标题 | 不产出配料；组内子 bullet 正常解析 | — |
| `Masala 粉一包` / `番茄🍅` / `两段葱段` | 剥离包装量词、emoji、前导数量限定；正文进 note | — |
| `花椒 or 麻椒` / `A 或 B` / `茉莉绿茶茶叶/苏打气泡水二选一` | 无量并列时拆成多条 `amount=null`；`或者` 拆分不残留 `者` 前缀 | — |
| `蔬菜` / `香料` / `配菜` / `菌菇` | 灰区分类名保留，标 `categoryName: true` | 待人工复核 |
| `100ml-200ml/人` | 区间取上界 + `perServing`，不把 `/人` 误并进 note | `perServing: true` |
| `电饭煲` / `不粘锅` / `容器` / `烤箱` / `汤匙` / `打蛋器` / `电饼铛` / `蒸笼` / `蒸篦子` / `明火` 等 | 判为工具/热源，不进 ingredients | `equipment_removed` |
| `⅛ cup`、`2½ cup`、`≥30 mL` | 分数字符、混合分数、比较符归一 | — |
| `## 计算` 未覆盖的必备原料名 | 一律补入 `amount=null`（去工具/兜底句/子串重复） | `fromIngredientsList` + `main_ingredient_recovered` |

**未生成**：`normName`、`aisle`、`tags`（属 DEV-1-06/07/09）。记录里用 `pendingFields` 显式声明，
避免下游把空值当成“已归一”。

## 异常码

| code | 含义 |
|---|---|
| `empty_step` / `empty_steps` | 编号项剥离图片后为空 / 整节无步骤 |
| `abnormal_unit` | 单位不在白名单且无法拆分，`amount` 置 null |
| `amount_unit_missing` | 有数字无单位，`amount` 置 null |
| `amount_vague` | 适量/少许/两三个等不可可靠缩放 |
| `ingredient_without_amount` | 原料条目未给量 |
| `compound_ingredient_line` | 一行写了多份原料，已按逗号拆分 |
| `cooktime_missing` / `servings_missing` / `missing_title` | 字段缺失 |
| `servings_range_ambiguous` | “2-4 人”，取了下界 |
| `ingredients_from_equipment_section` | `## 计算` 无内容，退回原料节 |
| `ingredient_formula_amount` | 公式型用量，`amount` 置 null，公式进 `note` |
| `ingredient_identity_lost` | 纯数量残片（如“2 片”）无法恢复食材主体，未产出配料 |
| `ingredient_line_unparsed` | 散文/条件/公式行等非配料行；`detail` 保存**原始整行**（≤120 字），并附 `sourceLine` 行号 |
| `ingredients_merged_from_list` | 从必备原料补名称的菜谱数 |
| `unit_name_mismatch` | 液体用了离散单位（如「水 1 个」），不产出配料 |
| `main_ingredient_recovered` | 每条被补回的主料名称（防「主料静默缺失」） |
| `prose_block_skipped` / `equipment_removed` | 被排除的计量说明小节 / 厨具条目 |
| `process_note_skipped` | 无量且仅用于封口/压重的工艺辅料（如「面团（封锅口用）」），不产出配料 |
| `skipped_unit_conversion` | `1 汤匙 = 15ml` 之类换算定义，跳过 |
| `image_removed` / `external_link_removed` | 已剥离的图片/外链数量 |

## 边界

- 源目录（`prompts/temps/**`）只读：脚本不写、不 `git` 操作、不下载图片。
- 脚本不判断原创度；SQLite 样本的 `riskFlags` 只是结构/重复度信号，人工裁定项见回执。
- 无法可靠结构化的配料行宁可丢弃并记异常，也不写猜测值；异常明细保留原始文本。
