"""DEV-1-01~03 ETL 回归测试。

覆盖：标准菜谱、可选字段缺失、重复菜名、空步骤、图片/外链剥离、
异常单位、重复运行确定性，以及 SQLite 只读抽样的确定性。
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import howtocook_parser as htc  # noqa: E402
import sqlite_sample as sql  # noqa: E402
import etl_paths as paths  # noqa: E402

STANDARD_MD = """# 番茄炒蛋的做法

这是一道家常菜，从备菜到出锅大约只需 15 分钟。

预估烹饪难度：★★

预估卡路里：180 大卡

## 必备原料和工具

- 番茄
- 鸡蛋
- 炒锅

## 计算

一份正好够 2 个人吃。

- 番茄 2 个
- 鸡蛋 3 个
- 盐 3g

## 操作

1. 番茄切块。
2. 鸡蛋打散。
3. 热油炒蛋，盛出后炒番茄，回锅翻炒出锅。

## 附加内容

无。
"""

MINIMAL_MD = """# 白粥的做法

简单。

## 必备原料和工具

- 大米

## 计算

- 大米 100g

## 操作

1. 煮。
"""

EMPTY_STEPS_MD = """# 炒饭的做法

## 计算

- 米饭 300g

## 操作

1.
2. ![成品图](./a.png)
3. 出锅。
"""

NO_STEPS_MD = """# 凉水的做法

## 计算

- 水 500ml

## 操作

"""

ABNORMAL_MD = """# 怪味菜的做法

## 计算

- 盐 3 坨
- 糖 5
- 醋 适量
- 八角 两个
- 花椒 5g-10g
- 猪肉 一斤半
"""

IMAGE_MD = """# 有图菜的做法

![成品](./hero.png)

正文见[外部链接](https://example.com/a) ，图片 <img src="https://cdn.example.com/x.jpg"> 。

## 计算

- 土豆 2 个

## 操作

1. 参见 https://example.org/b 处理。
2. 出锅。
"""

GROUP_MD = """# 炖菜的做法

## 计算

- 小料
  - 葱一根，姜四片
  - 花椒 3g
- 土豆 2 个

## 操作

### 备菜

1. 切块。
   - 土豆切成 5cm 块
2. 下锅。

### 炖煮

1. 小火炖 30 分钟。
"""

MULTIPLIER_MD = """# 熬豆角的做法

## 计算

- 豆角 300g * 2 人
- 螺丝椒（可选）2 个 * 2 人

## 操作

1. 炖。
"""

FORMULA_MD = """# 冷吃兔的做法

## 计算

- 盐量 = 兔肉斤数 * 2 克
- 姜量 = 蒜量
- 清水 = 50g
- 1 汤匙 = 15ml

## 操作

1. 炒。
"""

COMPOUND_MD = """# 啤酒鸭的做法

## 计算

- 鸭肉（半只,1 kg,让市场老板剁成小块）
- 青椒 2 条，红椒 1 条 （ 长度 10 厘米到 15 厘米 之间都可以）（切段 或者切片都可以， 2 厘米一段）
- 大葱 2 根  1 根切段,1 根备用
- 蒜苗 2 根 切段备用
- 桂皮 4 厘米一小片
- 小米辣 3 颗，切两段即可(不吃辣的可以不用

## 操作

1. 焖。
"""

PURE_QTY_MD = """# 黑鳕鱼的做法

## 计算

- 黑鳕鱼，带皮，2 片，450g（本菜谱主角，所有调料可根据鳕鱼的实际重量进行比例调整）
- 2 片

## 操作

1. 蒸。
"""

QUANTITY_EXPR_MD = """# 香料水的做法

## 计算

- 西红柿 2～3 个
- 盐 1/4 茶匙
- 生粉 2 1/2 茶匙
- 米酒 10 + 25 ml
- 鸡翅 10 ～ 12 只
- 1 : 1 蔗糖糖浆 10 g

## 操作

1. 混合。
"""

PIZZA_MD = """# 披萨饼皮的做法

预估烹饪难度：★★

## 计算

- 面粉 125g x 4= 500g，
- 水 70 x 5 = 350g，
- 30 ℃ 温水 100ml

## 操作

1. 和面。
"""

HONGSAOYU_MD = """# 红烧鱼的做法

## 计算

* 鱼 建议新手以一条中等大小的鲫鱼上手，提前划好花刀
* 蚝油，5g 即可，和味精一个道理
* 小米椒 1-2，不放也可以，过来人的经验，最多放 2 个，不然辣度过高要菊花残。
* 姜丝，以正常老姜切 2-3 片，然后片丝即可
* 盐 10g

## 操作

1. 烧。
"""

ZIRAN_MD = """# 孜然牛肉的做法

## 计算

* 青椒用量为 2 颗/人, 每颗 100g
* 牛肉用量为 250 g/人
* 葱用量为 1 根/人, 每颗 20g

## 操作

1. 炒。
"""

PROSE_WITH_LINE_MD = """# 长散文的做法

## 计算

- 盐 5g
- 一碗容量是 500ml，用来盛放所有材料并搅拌均匀

## 操作

1. 混合。
"""

MEASURE_NOTE_MD = """# 西红柿酱的做法

## 必备原料和工具

- 西红柿
- 葱
- 盐

## 计算

以下为制作一锅酱所需的原料量：

- 西红柿 2～3 个，单个参考重量约 150～200 g，总计约 300～600 g。
- 葱约 2 cm 长的一段。
- 盐 3 g

计量说明：

- 西红柿建议选择较大的成熟果实，单个大小可参考大号好丽友派。300～600 g 为参考范围。
- 预估热量以 450 g 西红柿、17.5 ml 食用油计算，为整锅酱汁的近似值。
- 每平匙约能盛装 2 g 食盐。

## 操作

1. 炒。
"""

FRACTION_MD = """# 面包的做法

## 计算

- 糖或糖浆 ⅛ cup
- 面粉 2½ cup
- 水 ≥30 mL
- 菜椒甜椒各一个，各 50g

## 操作

1. 烤。
"""

EQUIPMENT_MD = """# 焖饭的做法

## 计算

- 米 200g
- 电饭煲
- 不粘锅：油汇聚成滴后要散布

## 操作

1. 煮。
"""

BAD_INGREDIENT_NAME_RE = re.compile(
    r"\d\s*(?:g|kg|ml|L|克|千克|毫升|升|个|只|根|片|段|瓣|颗|粒|枚|条|张|块|把|斤|两|厘米|cm|mm)"
    r"|[（）()]|[*×=]|℃|\s[xX]\s*\d"
    r"|每颗|每个|每只|每份|直径|半径|厚度|长度|宽度|容量|体积|质量|数量|原则|道理|建议|新手"
    r"|最多放|至少|根据|如果|可以加入|足够|的时候|±"
    r"|^各|^第\s*\d|^的|[≥≤＞＜]|[⅛¼½¾⅓⅔⅜⅝⅞⅕⅖⅗⅘⅙⅚]"
    r"|电饭煲|不粘锅|铁锅|高压锅|容器|炒锅|汤锅|蒸锅"
    r"|可按|可再|可准备|混合后共|自行|向下取整|尽量"
)


def write_recipe(root: Path, rel: str, text: str) -> Path:
    target = root / "dishes" / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


class ParserTests(unittest.TestCase):
    def test_standard_recipe_extracts_core_fields(self):
        record, issues = htc.parse_recipe(STANDARD_MD, "dishes/vegetable_dish/番茄炒蛋.md")

        self.assertEqual(record["name"], "番茄炒蛋")
        self.assertEqual(record["category"], "素菜")
        self.assertEqual(record["cookTimeMin"], 15)
        self.assertEqual(record["difficultyStars"], 2)
        self.assertEqual(record["difficulty"], 1)
        self.assertEqual(record["servingsBase"], 2)
        self.assertEqual(record["caloriesKcal"], 180)
        self.assertEqual(record["steps"][0], "番茄切块。")
        self.assertEqual(len(record["steps"]), 3)

        first = record["ingredients"][0]
        self.assertEqual(first["name"], "番茄")
        self.assertEqual(first["amount"], 2)
        self.assertEqual(first["unit"], "个")
        self.assertEqual(first["amountRaw"], "2 个")
        self.assertEqual([i for i in issues if i["code"] != "equipment_removed"], [])

    def test_optional_fields_missing_are_reported_not_fatal(self):
        record, issues = htc.parse_recipe(MINIMAL_MD, "dishes/staple/白粥.md")

        self.assertIsNone(record["difficulty"])
        self.assertIsNone(record["cookTimeMin"])
        self.assertIsNone(record["servingsBase"])
        self.assertIsNone(record["caloriesKcal"])
        self.assertEqual(len(record["steps"]), 1)
        codes = {i["code"] for i in issues}
        self.assertTrue({"difficulty_missing", "cooktime_missing", "servings_missing"} <= codes)

    def test_missing_title_falls_back_to_filename(self):
        record, issues = htc.parse_recipe("## 计算\n\n- 水 1L\n", "dishes/drink/凉白开.md")

        self.assertEqual(record["name"], "凉白开")
        self.assertIn("missing_title", {i["code"] for i in issues})

    def test_duplicate_names_are_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            out = Path(tmp) / "out"
            write_recipe(root, "meat_dish/红烧肉.md", "# 红烧肉的做法\n\n## 操作\n\n1. 炖。\n")
            write_recipe(root, "vegetable_dish/红烧肉.md", "# 红烧肉的做法\n\n## 操作\n\n1. 炖。\n")
            write_recipe(root, "soup/番茄汤.md", "# 番茄汤的做法\n\n## 操作\n\n1. 煮。\n")

            summary = htc.build_dataset(root, out, commit="test")

            self.assertEqual(summary["totals"]["inputFiles"], 3)
            self.assertEqual(summary["quality"]["duplicateNameGroups"], 1)
            groups = summary["quality"]["duplicateNames"]
            self.assertEqual(groups[0]["name"], "红烧肉")
            self.assertEqual(len(groups[0]["paths"]), 2)

    def test_empty_steps_are_reported(self):
        record, issues = htc.parse_recipe(EMPTY_STEPS_MD, "dishes/staple/炒饭.md")
        self.assertEqual(record["steps"], ["出锅。"])
        self.assertEqual([i["code"] for i in issues].count("empty_step"), 2)

        empty_record, empty_issues = htc.parse_recipe(NO_STEPS_MD, "dishes/drink/凉水.md")
        self.assertEqual(empty_record["steps"], [])
        self.assertIn("empty_steps", {i["code"] for i in empty_issues})

    def test_image_and_external_links_are_stripped(self):
        record, issues = htc.parse_recipe(IMAGE_MD, "dishes/vegetable_dish/有图菜.md")
        payload = json.dumps(record, ensure_ascii=False)

        self.assertNotIn("http", payload)
        self.assertNotIn("![", payload)
        self.assertNotIn("<img", payload)
        self.assertEqual(record["images"], [])
        self.assertIn("外部链接", record["summary"])

        codes = [i["code"] for i in issues]
        self.assertEqual(codes.count("image_removed"), 2)
        self.assertEqual(codes.count("external_link_removed"), 2)

    def test_abnormal_units_and_amounts_are_flagged(self):
        record, issues = htc.parse_recipe(ABNORMAL_MD, "dishes/vegetable_dish/怪味菜.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIsNone(by_name["盐"]["amount"])
        self.assertEqual(by_name["盐"]["amountRaw"], "3 坨")
        self.assertIsNone(by_name["糖"]["amount"])
        self.assertEqual(by_name["糖"]["amountRaw"], "5")
        self.assertIsNone(by_name["醋"]["amount"])
        self.assertEqual(by_name["八角"]["amount"], 2)
        self.assertEqual(by_name["八角"]["unit"], "个")
        self.assertEqual(by_name["花椒"]["amount"], 10)
        self.assertEqual(by_name["花椒"]["unit"], "g")
        self.assertEqual(by_name["猪肉"]["amount"], 1.5)
        self.assertEqual(by_name["猪肉"]["unit"], "斤")

        codes = {i["code"] for i in issues}
        self.assertIn("abnormal_unit", codes)
        self.assertIn("amount_unit_missing", codes)
        self.assertIn("amount_vague", codes)

    def test_group_headers_and_nested_steps(self):
        record, _ = htc.parse_recipe(GROUP_MD, "dishes/meat_dish/炖菜.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertNotIn("小料", names)
        self.assertEqual(by_name["葱"]["group"], "小料")
        self.assertEqual(by_name["姜"]["group"], "小料")
        self.assertEqual(by_name["花椒"]["amount"], 3)
        self.assertEqual(by_name["花椒"]["group"], "小料")
        self.assertNotIn("group", by_name["土豆"])
        self.assertEqual(len(record["steps"]), 3)
        self.assertIn("土豆切成 5cm 块", record["steps"][0])

    def test_trailing_serving_multiplier_is_stripped(self):
        record, _ = htc.parse_recipe(MULTIPLIER_MD, "dishes/vegetable_dish/熬豆角.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(set(by_name), {"豆角", "螺丝椒"})
        self.assertEqual(by_name["豆角"]["amount"], 300)
        self.assertEqual(by_name["豆角"]["unit"], "g")
        self.assertTrue(by_name["豆角"]["scaledByServings"])
        self.assertEqual(by_name["豆角"]["note"], "×2 人")
        self.assertEqual(by_name["螺丝椒"]["amount"], 2)
        self.assertEqual(by_name["螺丝椒"]["note"], "可选；×2 人")

    def test_formula_amount_keeps_identity_without_fake_quantity(self):
        record, issues = htc.parse_recipe(FORMULA_MD, "dishes/meat_dish/冷吃兔.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(set(by_name), {"盐", "姜", "清水"})
        self.assertIsNone(by_name["盐"]["amount"])
        self.assertIn("兔肉斤数", by_name["盐"]["note"])
        self.assertIsNone(by_name["姜"]["amount"])
        self.assertIn("蒜量", by_name["姜"]["note"])
        self.assertEqual(by_name["清水"]["amount"], 50)
        self.assertEqual(by_name["清水"]["unit"], "g")
        self.assertNotIn("汤匙", by_name)

        codes = {i["code"] for i in issues}
        self.assertIn("ingredient_formula_amount", codes)
        self.assertIn("skipped_unit_conversion", codes)

    def test_compound_lines_do_not_leak_fragments(self):
        record, _ = htc.parse_recipe(COMPOUND_MD, "dishes/meat_dish/啤酒鸭.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(names, ["鸭肉", "青椒", "红椒", "大葱", "蒜苗", "桂皮", "小米辣"])
        self.assertNotIn("备用", names)
        self.assertEqual(by_name["鸭肉"]["amount"], 0.5)
        self.assertEqual(by_name["鸭肉"]["unit"], "只")
        self.assertIn("1 kg", by_name["鸭肉"]["note"])
        self.assertEqual(by_name["青椒"]["amount"], 2)
        self.assertEqual(by_name["红椒"]["amount"], 1)
        self.assertEqual(by_name["大葱"]["amount"], 2)
        self.assertIn("1 根备用", by_name["大葱"]["note"])
        self.assertEqual(by_name["蒜苗"]["amount"], 2)
        self.assertEqual(by_name["桂皮"]["amount"], 1)
        self.assertEqual(by_name["桂皮"]["unit"], "片")
        self.assertIn("4 厘米", by_name["桂皮"]["note"])

    def test_pure_quantity_lines_do_not_become_ingredients(self):
        record, issues = htc.parse_recipe(PURE_QTY_MD, "dishes/aquatic/黑鳕鱼.md")

        self.assertEqual([i["name"] for i in record["ingredients"]], ["黑鳕鱼"])
        self.assertEqual(record["ingredients"][0]["amount"], 450)
        self.assertEqual(record["ingredients"][0]["unit"], "g")
        self.assertIn("ingredient_identity_lost", {i["code"] for i in issues})

    def test_quantity_expressions_are_normalized(self):
        record, _ = htc.parse_recipe(QUANTITY_EXPR_MD, "dishes/soup/香料水.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(by_name["西红柿"]["amount"], 3)
        self.assertEqual(by_name["盐"]["amount"], 0.25)
        self.assertEqual(by_name["生粉"]["amount"], 2.5)
        self.assertEqual(by_name["米酒"]["amount"], 35)
        self.assertEqual(by_name["鸡翅"]["amount"], 12)
        self.assertEqual(by_name["蔗糖糖浆"]["amount"], 10)
        self.assertIn("1:1", by_name["蔗糖糖浆"]["note"].replace(" ", ""))

    def test_ascii_x_multiplier_and_celsius_prefix(self):
        record, _ = htc.parse_recipe(PIZZA_MD, "dishes/staple/披萨饼皮.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(set(by_name), {"面粉", "水", "温水"})
        self.assertEqual(by_name["面粉"]["amount"], 500)
        self.assertEqual(by_name["面粉"]["unit"], "g")
        self.assertEqual(by_name["水"]["amount"], 350)
        self.assertEqual(by_name["温水"]["amount"], 100)
        self.assertEqual(by_name["温水"]["unit"], "ml")
        self.assertIn("30", by_name["温水"]["note"])

    def test_prose_tails_do_not_create_ingredients(self):
        record, _ = htc.parse_recipe(HONGSAOYU_MD, "dishes/aquatic/红烧鱼.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("蚝油", names)
        self.assertEqual(by_name["蚝油"]["amount"], 5)
        self.assertIn("盐", names)
        self.assertEqual(by_name["盐"]["amount"], 10)
        self.assertIn("鱼", names)
        self.assertIsNone(by_name["鱼"]["amount"])
        for banned in ("和味精", "最多放", "以正常老姜切"):
            self.assertNotIn(banned, names)
        for ingredient in record["ingredients"]:
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_per_piece_prose_is_not_an_ingredient(self):
        record, _ = htc.parse_recipe(ZIRAN_MD, "dishes/meat_dish/孜然牛肉.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertNotIn("每颗", by_name)
        self.assertEqual(by_name["青椒"]["amount"], 2)
        self.assertEqual(by_name["青椒"]["unit"], "颗")
        self.assertIn("每颗 100g", by_name["青椒"]["note"])
        self.assertEqual(by_name["牛肉"]["amount"], 250)

    def test_unparsed_line_keeps_source_line_and_full_text(self):
        expected_line = next(
            number for number, line in enumerate(PROSE_WITH_LINE_MD.splitlines(), 1)
            if "一碗容量是" in line
        )
        record, issues = htc.parse_recipe(PROSE_WITH_LINE_MD, "dishes/soup/长散文.md")

        self.assertEqual([i["name"] for i in record["ingredients"]], ["盐"])
        unparsed = [i for i in issues if i["code"] == "ingredient_line_unparsed"]
        self.assertEqual(len(unparsed), 1)
        self.assertEqual(unparsed[0]["sourceLine"], expected_line)
        self.assertIn("一碗容量是", unparsed[0]["detail"])
        self.assertIn("搅拌均匀", unparsed[0]["detail"])

    def test_measurement_note_block_is_not_ingredients(self):
        record, issues = htc.parse_recipe(MEASURE_NOTE_MD, "dishes/condiment/西红柿酱.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(set(by_name), {"西红柿", "葱", "盐"})
        self.assertEqual(by_name["西红柿"]["amount"], 3)
        self.assertEqual(by_name["盐"]["amount"], 3)
        self.assertEqual(by_name["葱"]["amount"], 1)
        self.assertEqual(by_name["葱"]["unit"], "段")
        for banned in ("预估热量以", "每平匙", "总计", "单个参考重", "成熟果实"):
            self.assertNotIn(banned, by_name)
        self.assertIn("prose_block_skipped", {i["code"] for i in issues})

    def test_fraction_and_comparison_prefixes(self):
        record, _ = htc.parse_recipe(FRACTION_MD, "dishes/staple/面包.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(by_name["糖或糖浆"]["amount"], 0.125)
        self.assertEqual(by_name["糖或糖浆"]["unit"], "杯")
        self.assertEqual(by_name["面粉"]["amount"], 2.5)
        self.assertEqual(by_name["水"]["amount"], 30)
        self.assertEqual(by_name["菜椒甜椒"]["amount"], 1)
        self.assertNotIn("各", by_name)

    def test_equipment_is_not_an_ingredient(self):
        record, issues = htc.parse_recipe(EQUIPMENT_MD, "dishes/staple/焖饭.md")

        self.assertEqual([i["name"] for i in record["ingredients"]], ["米"])
        self.assertIn("equipment_removed", {i["code"] for i in issues})

    def test_two_runs_produce_identical_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            write_recipe(root, "vegetable_dish/番茄炒蛋.md", STANDARD_MD)
            write_recipe(root, "staple/白粥.md", MINIMAL_MD)
            write_recipe(root, "drink/有图菜.md", IMAGE_MD)
            write_recipe(root, "soup/怪味菜.md", ABNORMAL_MD)

            out_a = Path(tmp) / "a"
            out_b = Path(tmp) / "b"
            htc.build_dataset(root, out_a, commit="test")
            htc.build_dataset(root, out_b, commit="test")

            for name in ("howtocook_recipes.json", "howtocook_file_map.json",
                         "howtocook_anomalies.json", "howtocook_parse_report.json"):
                self.assertEqual((out_a / name).read_bytes(), (out_b / name).read_bytes(), name)


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class RealSourceRegressionTests(unittest.TestCase):
    """针对 Wave 3 报告点名的真实源文件做结构化断言。"""

    def _load(self, rel):
        text = (paths.HOWTOCOOK_DIR / rel).read_text(encoding="utf-8")
        return htc.parse_recipe(text, rel)

    def test_lengchitu_formula_rows_keep_identity(self):
        record, _ = self._load("dishes/meat_dish/冷吃兔.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(len(record["ingredients"]), 18)
        self.assertEqual(record["ingredients"][0]["name"], "盐")
        self.assertIn("兔肉", by_name)
        self.assertIsNone(by_name["盐"]["amount"])
        self.assertIn("兔肉斤数", by_name["盐"]["note"])
        for ingredient in record["ingredients"]:
            self.assertNotIn("兔肉斤数", ingredient["name"])
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_shanbei_doujiao_multiplier_rows(self):
        record, _ = self._load("dishes/vegetable_dish/陕北熬豆角.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(len(record["ingredients"]), 12)
        self.assertEqual(by_name["豆角"]["amount"], 300)
        self.assertEqual(by_name["豆角"]["unit"], "g")
        self.assertTrue(by_name["豆角"]["scaledByServings"])
        self.assertEqual(by_name["土豆"]["amount"], 1)
        for ingredient in record["ingredients"]:
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_xiangcun_pijiuya_compound_rows(self):
        record, _ = self._load("dishes/meat_dish/乡村啤酒鸭.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertNotIn("备用", names)
        self.assertNotIn("一段）", names)
        self.assertEqual(by_name["鸭肉"]["amount"], 0.5)
        self.assertEqual(by_name["青椒"]["amount"], 2)
        self.assertEqual(by_name["红椒"]["amount"], 1)
        self.assertEqual(by_name["大葱"]["amount"], 2)
        self.assertEqual(by_name["蒜苗"]["amount"], 2)
        self.assertEqual(by_name["桂皮"]["amount"], 1)
        for ingredient in record["ingredients"]:
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_weibo_heiduoyu_pure_quantity_rows(self):
        record, _ = self._load("dishes/aquatic/微波葱姜黑鳕鱼.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertEqual(names[0], "黑鳕鱼")
        self.assertEqual(record["ingredients"][0]["amount"], 450)
        self.assertEqual(record["ingredients"][0]["unit"], "g")
        self.assertNotIn("（本菜谱主角", names)
        self.assertNotIn("2 片", names)
        self.assertEqual(len(record["ingredients"]), 8)

    def test_shanxi_tomato_sauce_measurement_notes(self):
        record, _ = self._load("dishes/condiment/山西炒西红柿酱.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("葱", names)
        for banned in ("预估热量以", "每平匙", "总计", "单个参考重",
                       "食用油及其余调味料计算", "食盐与鸡精使用同", "成熟果实"):
            self.assertFalse(any(banned in name for name in names), banned)
        for ingredient in record["ingredients"]:
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_frozen_dumplings_and_wontons_keep_main(self):
        dumpling, _ = self._load("dishes/semi-finished/速冻水饺.md")
        wonton, _ = self._load("dishes/semi-finished/速冻馄饨.md")

        self.assertIn("速冻水饺", [i["name"] for i in dumpling["ingredients"]])
        wonton_names = [i["name"] for i in wonton["ingredients"]]
        self.assertIn("速冻馄饨", wonton_names)
        self.assertNotIn("当所有馄饨放入电饭煲中时", wonton_names)

    def test_egg_tart_shell_restored(self):
        record, _ = self._load("dishes/dessert/烤蛋挞/烤蛋挞.md")
        self.assertIn("蛋挞皮", [i["name"] for i in record["ingredients"]])

    def test_zhajiangmian_noodles_and_garlic(self):
        record, _ = self._load("dishes/staple/炸酱面.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("面条", names)
        self.assertIn("蒜", names)

    def test_bread_fractions_and_rice_cooker_equipment(self):
        bread, _ = self._load("dishes/staple/基础牛奶面包/基础牛奶面包.md")
        bread_by_name = {i["name"]: i for i in bread["ingredients"]}
        self.assertEqual(bread_by_name["糖或糖浆"]["amount"], 0.125)

        rice, _ = self._load("dishes/staple/米饭/电饭煲蒸米饭.md")
        rice_names = [i["name"] for i in rice["ingredients"]]
        self.assertIn("米", rice_names)
        self.assertNotIn("电饭煲", rice_names)
        self.assertFalse(any(name.startswith("第") for name in rice_names))

    def test_misc_pseudo_prefix_rows(self):
        doujiao, _ = self._load("dishes/staple/豆角焖面/豆角焖面.md")
        self.assertEqual({i["name"]: i for i in doujiao["ingredients"]}["十三香"]["amount"], 1)

        yushui, _ = self._load("dishes/aquatic/水煮鱼.md")
        self.assertIn("蔬菜", [i["name"] for i in yushui["ingredients"]])

        tangyuan, _ = self._load("dishes/semi-finished/速冻汤圆/速冻汤圆.md")
        self.assertEqual({i["name"]: i for i in tangyuan["ingredients"]}["速冻汤圆"]["amount"], 11)

        nori, _ = self._load("dishes/soup/紫菜蛋花汤.md")
        self.assertEqual({i["name"]: i for i in nori["ingredients"]}["干紫菜"]["amount"], 10)

        orleans, _ = self._load("dishes/meat_dish/奥尔良风味烤鸡腿/奥尔良风味烤鸡腿.md")
        self.assertEqual({i["name"]: i for i in orleans["ingredients"]}["水"]["amount"], 30)

        puji, _ = self._load("dishes/vegetable_dish/蒲烧茄子.md")
        puji_names = [i["name"] for i in puji["ingredients"]]
        self.assertNotIn("不粘锅", puji_names)
        self.assertNotIn("铁锅", puji_names)

        xinjiang, _ = self._load("dishes/meat_dish/新疆大盘鸡/新疆大盘鸡.md")
        self.assertNotIn("各", [i["name"] for i in xinjiang["ingredients"]])

    def test_pizza_crust_ascii_multiplier_rows(self):
        record, _ = self._load("dishes/staple/披萨饼皮/披萨饼皮.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(set(by_name), {"面粉", "水", "橄榄油", "酵母粉", "盐", "糖"})
        self.assertEqual(by_name["面粉"]["amount"], 500)
        self.assertEqual(by_name["水"]["amount"], 350)
        self.assertEqual(by_name["橄榄油"]["amount"], 35)
        self.assertEqual(by_name["酵母粉"]["amount"], 5)
        self.assertEqual(by_name["盐"]["amount"], 3)
        self.assertEqual(by_name["糖"]["amount"], 3)

    def test_hongshaoyu_prose_rows(self):
        record, _ = self._load("dishes/aquatic/红烧鱼.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("鱼", names)
        self.assertIsNone(by_name["鱼"]["amount"])
        self.assertEqual(by_name["蚝油"]["amount"], 5)
        self.assertEqual(by_name["盐"]["amount"], 10)
        for banned in ("和味精", "最多放", "以正常老姜切"):
            self.assertNotIn(banned, names)
        for ingredient in record["ingredients"]:
            self.assertIsNone(BAD_INGREDIENT_NAME_RE.search(ingredient["name"]), ingredient["name"])

    def test_ziran_niurou_per_piece_rows(self):
        record, _ = self._load("dishes/meat_dish/孜然牛肉.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertNotIn("每颗", by_name)
        self.assertEqual(by_name["青椒"]["amount"], 2)
        self.assertEqual(by_name["牛肉"]["amount"], 250)
        self.assertEqual(by_name["小米椒"]["amount"], 3)

    def test_luosixia_main_ingredient_restored(self):
        record, _ = self._load("dishes/aquatic/芥末黄油罗氏虾/芥末黄油罗氏虾.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("罗氏虾", by_name)
        self.assertEqual(by_name["罗氏虾"]["unit"], "斤")
        self.assertIn("市场价", by_name["罗氏虾"]["note"])

    def test_liangban_muer_dry_and_wet(self):
        record, _ = self._load("dishes/vegetable_dish/凉拌木耳/凉拌木耳.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(by_name["干木耳"]["amount"], 20)
        self.assertEqual(by_name["干木耳"]["unit"], "g")
        self.assertEqual(by_name["湿木耳"]["amount"], 120)

    def test_suanla_juegenfen_ratio_and_main_ingredient(self):
        record, _ = self._load("dishes/staple/酸辣蕨根粉.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        for expected in ("蕨根粉", "酱油", "醋", "油泼辣子"):
            self.assertIn(expected, names)
        self.assertIsNone(by_name["酱油"]["amount"])
        self.assertIn("3:2:2", by_name["酱油"]["note"].replace(" ", ""))

    def test_guilin_shibaniang_enumerations(self):
        record, _ = self._load("dishes/meat_dish/桂林十八酿/桂林十八酿.md")
        names = [i["name"] for i in record["ingredients"]]

        for expected in ("青椒", "苦瓜", "茄子", "田螺", "豆腐", "香菇", "南瓜花",
                         "柚子", "笋", "冬瓜", "香芋", "蒜", "番茄", "豆芽", "蛋", "香菌"):
            self.assertIn(expected, names)
        self.assertNotIn("原则", names)
        self.assertGreaterEqual(len(names), 15)

    def test_mizhou_recovers_rice_and_water(self):
        record, _ = self._load("dishes/soup/米粥.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("米", names)
        self.assertIn("水", names)


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class CorpusInvariantTests(unittest.TestCase):
    """全量不变量：任何配料名都不得是数量残片、括号残片或运算符残句。"""

    def test_no_pseudo_ingredient_names_across_all_375(self):
        files = sorted(paths.HOWTOCOOK_DIR.glob("dishes/**/*.md"))
        self.assertEqual(len(files), 375)

        offenders = []
        for path in files:
            rel = path.relative_to(paths.HOWTOCOOK_DIR).as_posix()
            record, _ = htc.parse_recipe(path.read_text(encoding="utf-8"), rel)
            for ingredient in record["ingredients"]:
                name = ingredient["name"]
                if not name or BAD_INGREDIENT_NAME_RE.search(name):
                    offenders.append((rel, name))

        self.assertEqual(offenders, [])

    def test_no_equipment_or_bare_group_heading_across_all_375(self):
        files = sorted(paths.HOWTOCOOK_DIR.glob("dishes/**/*.md"))
        self.assertEqual(len(files), 375)

        offenders = []
        for path in files:
            rel = path.relative_to(paths.HOWTOCOOK_DIR).as_posix()
            record, _ = htc.parse_recipe(path.read_text(encoding="utf-8"), rel)
            for ingredient in record["ingredients"]:
                name = ingredient["name"]
                if htc._is_equipment(name) or (
                    name in htc.GROUP_HEADINGS and name not in htc.CATEGORY_NAMES
                ):
                    offenders.append((rel, name))

        self.assertEqual(offenders, [])

    def test_no_processing_or_prose_fragments_across_all_375(self):
        files = sorted(paths.HOWTOCOOK_DIR.glob("dishes/**/*.md"))
        self.assertEqual(len(files), 375)

        offenders = []
        for path in files:
            rel = path.relative_to(paths.HOWTOCOOK_DIR).as_posix()
            record, _ = htc.parse_recipe(path.read_text(encoding="utf-8"), rel)
            for ingredient in record["ingredients"]:
                name = ingredient["name"]
                note = ingredient.get("note") or ""
                if (
                    htc._is_processing_phrase(name)
                    or htc.SHAPE_NOTE_RE.fullmatch(name)
                    or name.startswith("者")
                    or name in PROCESSING_RESIDUE_NAMES
                    or (name == "面团" and "封锅" in note)
                ):
                    offenders.append((rel, name))

        self.assertEqual(offenders, [])


@unittest.skipUnless(paths.SQLITE_PATH.exists(), "recipe.sqlite 不存在，跳过真实库测试")
class SqliteSampleTests(unittest.TestCase):
    def test_sample_selection_and_artifacts_are_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "a"
            out_b = Path(tmp) / "b"
            summary_a = sql.build_artifacts(SQLITE_SOURCE=paths.SQLITE_PATH, out_dir=out_a, sample_size=8)
            summary_b = sql.build_artifacts(SQLITE_SOURCE=paths.SQLITE_PATH, out_dir=out_b, sample_size=8)

            self.assertEqual(summary_a, summary_b)
            self.assertGreaterEqual(summary_a["sampleCount"], 5)
            self.assertLessEqual(summary_a["sampleCount"], 10)
            for name in ("sqlite_schema.json", "sqlite_sample_recipes.json",
                         "sqlite_sample_recipes.md", "sqlite_corpus_signals.json"):
                self.assertEqual((out_a / name).read_bytes(), (out_b / name).read_bytes(), name)

            payload = (out_a / "sqlite_sample_recipes.json").read_text(encoding="utf-8")
            self.assertNotIn("picsum", payload)
            self.assertNotIn("/images/recipes/", payload)

            samples = json.loads(payload)
            for item in samples:
                self.assertTrue(item["humanReviewRequired"])
                self.assertIn("riskFlags", item)


LIQUID_UNIT_MD = """# 水饺的做法

## 计算

- 水 1 个
- 一个水饺约需要本身体积两倍的水

## 操作

1. 煮。
"""

PROSE_NAME_MD = """# 烤鸡的做法

## 计算

- 鸡腿肉用量通常来说为 1-2 个/人
- 调一个灵魂料汁儿
- 基于茉莉绿茶版本准备，一杯分量，约 380 毫升
- 盐 2 g/人

## 操作

1. 烤。
"""

MULTI_LIST_MD = """# 凉皮的做法

## 必备原料和工具

- 凉皮、面筋
- 盐、鸡精、蚝油、生抽、老抽、香油、香醋、芝麻酱（原味芝麻酱最佳）
- 花椒，香叶，香果，干线椒
- 盆、碗、盘子、蒜臼

## 计算

- 凉皮用量为 300 g/人 向下取整。

## 操作

1. 拌。
"""


class IntegrityRegressionTests(unittest.TestCase):
    """高置信结构化：不确定内容只进异常表，不进 ingredients[]。"""

    def test_liquid_with_discrete_unit_is_rejected(self):
        record, issues = htc.parse_recipe(LIQUID_UNIT_MD, "dishes/staple/水饺.md")
        units = [(i["name"], i["unit"]) for i in record["ingredients"] if i["name"] == "水"]
        self.assertNotIn("个", [unit for _, unit in units])
        self.assertIn("unit_name_mismatch", {i["code"] for i in issues})

    def test_prose_fragment_names_are_rejected(self):
        record, issues = htc.parse_recipe(PROSE_NAME_MD, "dishes/meat_dish/烤鸡.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("盐", names)
        for banned in ("鸡腿肉用量通常来说为", "调", "分量", "基于茉莉绿茶版本准备"):
            self.assertNotIn(banned, names)
        self.assertIn("ingredient_line_unparsed", {i["code"] for i in issues})

    def test_multi_item_bullets_are_itemized_or_disclosed(self):
        record, issues = htc.parse_recipe(MULTI_LIST_MD, "dishes/semi-finished/凉皮.md")
        names = [i["name"] for i in record["ingredients"]]

        for expected in ("盐", "鸡精", "蚝油", "生抽", "老抽", "香油", "香醋", "芝麻酱",
                         "花椒", "香叶", "香果", "干线椒", "凉皮", "面筋"):
            self.assertIn(expected, names)
        for equipment in ("盆", "碗", "盘子", "蒜臼"):
            self.assertNotIn(equipment, names)
        self.assertIn("equipment_removed", {i["code"] for i in issues})

    def test_per_serving_amount_is_marked(self):
        record, _ = htc.parse_recipe(
            "# 牛肉的做法\n\n## 计算\n\n- 牛肉 250 g/人\n\n## 操作\n\n1. 炒。\n",
            "dishes/meat_dish/牛肉.md",
        )
        ingredient = record["ingredients"][0]

        self.assertEqual(ingredient["name"], "牛肉")
        self.assertEqual(ingredient["amount"], 250)
        self.assertTrue(ingredient.get("perServing"))


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class IntegrityRealSourceTests(unittest.TestCase):
    """本轮点名的 15 道菜与厨具/假用量。"""

    def _load(self, rel):
        text = (paths.HOWTOCOOK_DIR / rel).read_text(encoding="utf-8")
        return htc.parse_recipe(text, rel)

    def test_italian_roast_chicken_prose_name(self):
        record, _ = self._load("dishes/meat_dish/意式烤鸡.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("鸡腿肉", names)
        self.assertNotIn("鸡腿肉用量通常来说为", names)
        self.assertIsNone(by_name_amount(record, "鸡腿肉"))

    def test_instant_noodle_pseudo_names(self):
        record, _ = self._load("dishes/staple/煮泡面加蛋.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertNotIn("能支撑", names)
        self.assertNotIn("单人", names)

    def test_blanched_choy_pseudo_names(self):
        record, _ = self._load("dishes/vegetable_dish/白灼菜心/白灼菜心.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertNotIn("调", names)
        self.assertNotIn("大蒜四", names)
        self.assertIn("大蒜", names)

    def test_south_braised_pork_prose_segments(self):
        record, _ = self._load("dishes/meat_dish/红烧肉/南派红烧肉.md")
        names = [i["name"] for i in record["ingredients"]]

        for banned in ("为炖煮时二次调味使用", "接受度调整至"):
            self.assertNotIn(banned, names)

    def test_passion_fruit_drink_prose_and_equipment(self):
        record, _ = self._load("dishes/drink/百香果橙子特调/百香果橙子特调.md")
        names = [i["name"] for i in record["ingredients"]]

        for banned in ("基于茉莉绿茶版本准备", "分量", "手动压汁器"):
            self.assertNotIn(banned, names)

    def test_frozen_dumpling_no_fake_water_unit(self):
        record, _ = self._load("dishes/semi-finished/速冻水饺.md")
        waters = [i for i in record["ingredients"] if i["name"] == "水"]

        self.assertFalse(any(i["unit"] == "个" for i in waters))

    def test_liangpi_condiments_restored(self):
        record, _ = self._load("dishes/semi-finished/凉皮.md")
        names = [i["name"] for i in record["ingredients"]]

        for expected in ("盐", "鸡精", "蚝油", "生抽", "老抽", "香油", "香醋", "芝麻酱"):
            self.assertIn(expected, names)
        for equipment in ("盆", "碗", "盘子", "蒜臼"):
            self.assertNotIn(equipment, names)

    def test_xinjiang_chicken_condiments_restored(self):
        record, _ = self._load("dishes/meat_dish/新疆大盘鸡/新疆大盘鸡.md")
        names = [i["name"] for i in record["ingredients"]]

        for expected in ("香叶", "香果", "生抽", "蚝油", "料酒"):
            self.assertIn(expected, names)

    def test_pan_fried_pork_belly_condiments_restored(self):
        record, _ = self._load("dishes/meat_dish/香煎五花肉/香煎五花肉.md")
        names = [i["name"] for i in record["ingredients"]]

        for expected in ("味精", "料酒", "豆瓣酱"):
            self.assertIn(expected, names)

    def test_tomato_beef_condiments_and_no_gas_stove(self):
        record, _ = self._load("dishes/meat_dish/西红柿牛腩/西红柿牛腩.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertNotIn("燃气灶", names)
        for expected in ("白胡椒粉", "白糖"):
            self.assertIn(expected, names)

    def test_chestnut_main_ingredient(self):
        record, _ = self._load("dishes/soup/山药南瓜炖鸡汤.md")
        self.assertIn("板栗", [i["name"] for i in record["ingredients"]])

    def test_hotpot_beef_roll_main_ingredient(self):
        record, _ = self._load("dishes/staple/韩式拌饭/韩式拌饭.md")
        self.assertIn("火锅牛肉卷", [i["name"] for i in record["ingredients"]])

    def test_mixed_grilled_fish_hotpot_base(self):
        record, _ = self._load("dishes/aquatic/混合烤鱼/烤鱼.md")
        self.assertIn("火锅底料", [i["name"] for i in record["ingredients"]])

    def test_rice_cake_alternatives_and_no_group_name(self):
        record, _ = self._load("dishes/staple/炒年糕.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("白粿", names)
        self.assertNotIn("调味料", names)

    def test_fried_dumpling_sesame_and_scallion(self):
        record, _ = self._load("dishes/breakfast/煎饺.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("芝麻", names)
        self.assertIn("葱花", names)

    def test_egg_fried_rice_catch_all_is_disclosed(self):
        record, issues = self._load("dishes/staple/蛋炒饭.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertNotIn("灯影牛肉丝/午餐肉/腊肠/卤肉...等熟肉（备选）", names)
        self.assertIn("ingredient_line_unparsed", {i["code"] for i in issues})

    def test_per_serving_flag_on_real_recipe(self):
        record, _ = self._load("dishes/meat_dish/孜然牛肉.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertTrue(by_name["青椒"].get("perServing"))
        self.assertTrue(by_name["牛肉"].get("perServing"))


def by_name_amount(record, name):
    for ingredient in record["ingredients"]:
        if ingredient["name"] == name:
            return ingredient["amount"]
    return None


PREFIX_NOISE_MD = """# 羊排的做法

## 必备原料和工具

- 必备：羊排（推荐买羔羊肩排）
- 必备：厨房纸
- 炒料：盐、味精、老抽
- 番茄🍅 4 个
- Masala 粉一包 50g
- 2cm 两段葱段、两片姜片，葱花、姜各 10g

## 计算

- 羊排 1 片约 160g
- 番茄 3 个

## 操作

1. 烤。
"""

PROCESSING_NOISE_MD = """# 加工注记的做法

## 计算

- 洋葱 1 个，切碎
- 生姜 8g，磨碎
- 花菜 1 个（约 300g），掰成小朵
- 鸡蛋 1 个，去壳后约 50g
- 食用油 700ml，实际消耗量会少于此数值
- 大蒜半瓣，切碎为蒜末
- 蒜瓣 3-4 个，拍碎或者切碎或者切片
- 青辣椒 2 根，切缝
- 奶酪 40-55g，若要烘烤额外准备 25g， 条状
- 藏红花 0.5g + 温牛奶 30ml（浸泡用）

## 操作

1. 炒。
"""

PROCESSING_REAL_SOURCES = {
    "红烧鱼": "dishes/aquatic/红烧鱼.md",
    "印度土豆花菜": "dishes/vegetable_dish/印度土豆花菜.md",
    "印度葫芦丸子": "dishes/vegetable_dish/印度葫芦丸子.md",
    "鹰嘴豆炸饼": "dishes/staple/鹰嘴豆炸饼.md",
    "红芸豆拌饭": "dishes/staple/红芸豆拌饭.md",
    "利提巧卡": "dishes/staple/利提巧卡.md",
    "印度烤饼": "dishes/staple/印度烤饼.md",
    "金针菇日本豆腐煲": "dishes/vegetable_dish/金针菇日本豆腐煲.md",
    "奶酪培根通心粉": "dishes/meat_dish/奶酪培根通心粉/奶酪培根通心粉.md",
    "黄油鸡": "dishes/meat_dish/黄油鸡.md",
    "印度焖饭": "dishes/staple/印度焖饭.md",
    "印度奶茶": "dishes/drink/印度奶茶.md",
    "炸鲜奶": "dishes/dessert/炸鲜奶/炸鲜奶.md",
    "蒜蓉空心菜": "dishes/vegetable_dish/蒜蓉空心菜/蒜蓉空心菜.md",
    "葱油桂鱼": "dishes/aquatic/葱油桂鱼/葱油桂鱼.md",
    "河南蒸面条": "dishes/staple/河南蒸面条/河南蒸面条.md",
}

PROCESSING_RESIDUE_NAMES = {
    "切碎", "磨碎", "切极细碎", "切缝", "掰成小朵", "切薄片", "拍开",
    "去壳后", "切碎为蒜末", "实际消耗量会少于此数值", "蒸笼", "蒸篦子",
    "全香料", "面团", "藏红花 + 温牛奶", "条状", "明火", "者切碎",
}


class FinalCleanupTests(unittest.TestCase):
    """组标题/包装量词/emoji/人均量的最后清理。"""

    def test_group_prefix_and_packaging_noise(self):
        record, _ = htc.parse_recipe(PREFIX_NOISE_MD, "dishes/meat_dish/羊排.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("羊排", names)
        self.assertNotIn("必备", names)
        self.assertNotIn("炒料", names)
        self.assertNotIn("厨房纸", names)
        self.assertNotIn("番茄🍅", names)
        self.assertNotIn("Masala 粉一包", names)
        self.assertIn("Masala 粉", names)
        self.assertNotIn("两段葱段", names)
        self.assertIn("葱段", names)
        self.assertIn("葱花", names)

    def test_per_serving_survives_name_salvage(self):
        record, _ = htc.parse_recipe(
            "# 炒河粉\n\n## 计算\n\n- 打碎的鸡蛋 1 个/人\n\n## 操作\n\n1. 炒。\n",
            "dishes/staple/炒河粉.md",
        )
        ingredient = record["ingredients"][0]

        self.assertEqual(ingredient["name"], "鸡蛋")
        self.assertTrue(ingredient.get("perServing"))


class ProcessingNoiseTests(unittest.TestCase):
    """验收 §9：逗号后的加工/散文注记不产出配料，50g 归属鸡蛋。"""

    def setUp(self):
        self.record, self.issues = htc.parse_recipe(PROCESSING_NOISE_MD, "dishes/test/加工注记.md")
        self.by_name = {i["name"]: i for i in self.record["ingredients"]}

    def test_processing_and_prose_are_notes_not_ingredients(self):
        self.assertEqual(
            set(self.by_name),
            {"洋葱", "生姜", "花菜", "鸡蛋", "食用油", "大蒜", "蒜瓣",
             "青辣椒", "奶酪", "藏红花", "温牛奶"},
        )
        for residue in PROCESSING_RESIDUE_NAMES:
            self.assertNotIn(residue, self.by_name)

    def test_dehusked_egg_keeps_fifty_grams_in_note(self):
        egg = self.by_name["鸡蛋"]

        self.assertEqual((egg["amount"], egg["unit"]), (1, "个"))
        self.assertIn("去壳后约 50g", egg["note"])
        self.assertFalse(any(i["amount"] == 50 for i in self.record["ingredients"]))

    def test_processing_notes_attach_to_previous_ingredient(self):
        expectations = {
            "洋葱": "切碎",
            "生姜": "磨碎",
            "花菜": "掰成小朵",
            "大蒜": "切碎为蒜末",
            "蒜瓣": "拍碎",
            "青辣椒": "切缝",
            "奶酪": "条状",
        }
        for name, note in expectations.items():
            self.assertIn(note, self.by_name[name]["note"], name)

    def test_plus_compound_splits_into_two_ingredients(self):
        self.assertEqual((self.by_name["藏红花"]["amount"], self.by_name["藏红花"]["unit"]), (0.5, "g"))
        self.assertEqual((self.by_name["温牛奶"]["amount"], self.by_name["温牛奶"]["unit"]), (30, "ml"))


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class ProcessingRealSourceTests(unittest.TestCase):
    """验收 §9 的 16 道菜：44 条残片清零，用量归属精确。"""

    def _load(self, rel):
        text = (paths.HOWTOCOOK_DIR / rel).read_text(encoding="utf-8")
        return htc.parse_recipe(text, rel)

    def test_no_processing_residue_across_16_recipes(self):
        for title, rel in PROCESSING_REAL_SOURCES.items():
            record, _ = self._load(rel)
            names = [i["name"] for i in record["ingredients"]]
            offenders = [
                name for name in names
                if name in PROCESSING_RESIDUE_NAMES
                or htc._is_processing_phrase(name)
                or name.startswith("者")
            ]
            self.assertEqual(offenders, [], title)

    def test_fried_milk_egg_attribution(self):
        record, _ = self._load(PROCESSING_REAL_SOURCES["炸鲜奶"])
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual((by_name["鸡蛋"]["amount"], by_name["鸡蛋"]["unit"]), (1, "个"))
        self.assertIn("去壳后约 50g", by_name["鸡蛋"]["note"])
        self.assertEqual((by_name["食用油"]["amount"], by_name["食用油"]["unit"]), (700, "ml"))
        self.assertIn("实际消耗量会少于此数值", by_name["食用油"]["note"])
        self.assertNotIn("去壳后", by_name)
        self.assertEqual([i for i in record["ingredients"] if i["amount"] == 50], [])

    def test_indian_vegetable_amounts_and_notes(self):
        record, _ = self._load(PROCESSING_REAL_SOURCES["印度土豆花菜"])
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual((by_name["土豆"]["amount"], by_name["土豆"]["unit"]), (2, "个"))
        self.assertEqual((by_name["花菜"]["amount"], by_name["花菜"]["unit"]), (1, "个"))
        self.assertEqual((by_name["生姜"]["amount"], by_name["生姜"]["unit"]), (8, "g"))
        self.assertEqual((by_name["大蒜"]["amount"], by_name["大蒜"]["unit"]), (3, "瓣"))
        self.assertIn("掰成小朵", by_name["花菜"]["note"])
        self.assertIn("磨碎", by_name["生姜"]["note"])

    def test_saffron_milk_compound_split_without_duplicate(self):
        record, issues = self._load(PROCESSING_REAL_SOURCES["印度焖饭"])
        by_name = {i["name"]: i for i in record["ingredients"]}
        names = [i["name"] for i in record["ingredients"]]

        self.assertEqual((by_name["藏红花"]["amount"], by_name["藏红花"]["unit"]), (0.5, "g"))
        self.assertEqual((by_name["温牛奶"]["amount"], by_name["温牛奶"]["unit"]), (30, "ml"))
        self.assertEqual(names.count("藏红花"), 1)
        self.assertNotIn("藏红花 + 温牛奶", names)
        self.assertNotIn("全香料", names)
        self.assertNotIn("面团", names)
        self.assertNotIn("牛奶", names)
        self.assertIn("process_note_skipped", {issue["code"] for issue in issues})

    def test_indian_tea_cardamom_note(self):
        record, _ = self._load(PROCESSING_REAL_SOURCES["印度奶茶"])
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual((by_name["绿色小豆蔻"]["amount"], by_name["绿色小豆蔻"]["unit"]), (2, "颗"))
        self.assertIn("拍开", by_name["绿色小豆蔻"]["note"])
        self.assertNotIn("拍开", by_name)

    def test_garlic_spinach_note(self):
        record, _ = self._load(PROCESSING_REAL_SOURCES["蒜蓉空心菜"])
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual((by_name["大蒜"]["amount"], by_name["大蒜"]["unit"]), (0.5, "个"))
        self.assertIn("切碎为蒜末", by_name["大蒜"]["note"])
        self.assertNotIn("切碎为蒜末", by_name)

    def test_steamer_and_rack_are_not_ingredients(self):
        fish, _ = self._load(PROCESSING_REAL_SOURCES["葱油桂鱼"])
        noodles, _ = self._load(PROCESSING_REAL_SOURCES["河南蒸面条"])
        fish_names = [i["name"] for i in fish["ingredients"]]
        noodle_names = [i["name"] for i in noodles["ingredients"]]
        fish_by_name = {i["name"]: i for i in fish["ingredients"]}
        noodle_by_name = {i["name"]: i for i in noodles["ingredients"]}

        self.assertNotIn("蒸笼", fish_names)
        self.assertNotIn("蒸篦子", noodle_names)
        self.assertEqual((fish_by_name["桂鱼"]["amount"], fish_by_name["桂鱼"]["unit"]), (1, "斤"))
        self.assertEqual((noodle_by_name["挂面"]["amount"], noodle_by_name["挂面"]["unit"]), (300, "g"))


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class FinalCleanupRealSourceTests(unittest.TestCase):
    """复核 §8 的 12 道菜。"""

    def _load(self, rel):
        text = (paths.HOWTOCOOK_DIR / rel).read_text(encoding="utf-8")
        return htc.parse_recipe(text, rel)

    def test_air_fryer_lamb_rack(self):
        record, _ = self._load("dishes/semi-finished/空气炸锅羊排/空气炸锅羊排.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("羊排", by_name)
        self.assertNotIn("必备", by_name)

    def test_air_fryer_chicken_wings(self):
        record, _ = self._load("dishes/semi-finished/空气炸锅鸡翅中/空气炸锅鸡翅中.md")
        self.assertNotIn("必备", [i["name"] for i in record["ingredients"]])

    def test_bonito_rice_required_prefix(self):
        record, _ = self._load("dishes/staple/鲣鱼海苔玉米饭/鲣鱼海苔玉米饭.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertNotIn("必备", names)
        for expected in ("东北米", "鲣鱼海苔碎", "玉米粒"):
            self.assertIn(expected, names)

    def test_rice_cooker_prose_fragments(self):
        record, _ = self._load("dishes/staple/米饭/电饭煲蒸米饭.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertFalse(any("食指" in name or "触及" in name for name in names))

    def test_chaohefen_group_and_main(self):
        record, _ = self._load("dishes/staple/炒河粉.md")
        names = [i["name"] for i in record["ingredients"]]
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertNotIn("炒料", names)
        self.assertIn("猪肉", names)
        self.assertIn("牛肉", names)
        self.assertTrue(by_name["鸡蛋"].get("perServing"))
        self.assertTrue(by_name["蒜瓣"].get("perServing"))

    def test_tomato_beef_scallion_and_wine(self):
        record, _ = self._load("dishes/meat_dish/西红柿牛腩/西红柿牛腩.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("葱段", names)
        self.assertNotIn("两段葱段", names)
        self.assertIn("黄酒", names)
        self.assertIn("葱花", names)

    def test_pakistani_curry_masala_and_tomato(self):
        record, _ = self._load("dishes/meat_dish/巴基斯坦牛肉咖喱/巴基斯坦牛肉咖喱.md")
        names = [i["name"] for i in record["ingredients"]]

        self.assertIn("Masala 粉", names)
        self.assertFalse(any("🍅" in name for name in names))
        self.assertFalse(any("一包" in name for name in names))
        self.assertEqual(names.count("番茄"), 1)

    def test_passion_fruit_soda_branch_is_kept_or_disclosed(self):
        record, issues = self._load("dishes/drink/百香果橙子特调/百香果橙子特调.md")
        names = [i["name"] for i in record["ingredients"]]
        disclosed = {i["detail"] for i in issues if i["code"] == "ingredient_line_unparsed"}

        kept = "苏打气泡水" in names
        self.assertTrue(kept or any("苏打气泡水" in detail for detail in disclosed))

    def test_vegetable_category_name_is_marked(self):
        record, _ = self._load("dishes/aquatic/水煮鱼.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("蔬菜", by_name)
        self.assertTrue(by_name["蔬菜"].get("categoryName"))

    def test_spice_category_name_is_marked(self):
        record, _ = self._load("dishes/meat_dish/牛排/牛排.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertIn("香料", by_name)
        self.assertTrue(by_name["香料"].get("categoryName"))

    def test_range_per_serving_is_not_truncated(self):
        record, _ = self._load("dishes/staple/米饭/煮锅蒸米饭.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(by_name["米"]["amount"], 200)
        self.assertEqual(by_name["米"]["unit"], "ml")
        self.assertIn("/人", by_name["米"]["amountRaw"])
        self.assertTrue(by_name["米"].get("perServing"))

    def test_group_heading_is_not_an_ingredient(self):
        record, _ = self._load("dishes/meat_dish/西红柿土豆炖牛肉/西红柿土豆炖牛肉.md")

        self.assertNotIn("小料", [i["name"] for i in record["ingredients"]])

    def test_tool_names_are_not_ingredients(self):
        for rel in (
            "dishes/meat_dish/牛排/牛排.md",
            "dishes/dessert/戚风蛋糕/戚风蛋糕.md",
            "dishes/dessert/提拉米苏/提拉米苏.md",
            "dishes/staple/烙饼/烙饼.md",
        ):
            record, _ = self._load(rel)
            names = [i["name"] for i in record["ingredients"]]
            for tool in ("汤匙", "打蛋器", "电动打蛋器", "电饼铛"):
                self.assertNotIn(tool, names)

    def test_inline_note_does_not_swallow_calculation_bullets(self):
        record, _ = self._load("dishes/meat_dish/土豆炖排骨/土豆炖排骨.md")
        by_name = {i["name"]: i for i in record["ingredients"]}

        self.assertEqual(by_name["肋排"]["amount"], 750)
        self.assertEqual(by_name["肋排"]["unit"], "g")
        self.assertEqual(by_name["开水"]["amount"], 700)

        pancake, _ = self._load("dishes/staple/烙饼/烙饼.md")
        pancake_by_name = {i["name"]: i for i in pancake["ingredients"]}
        self.assertEqual(pancake_by_name["面粉"]["amount"], 400)
        self.assertEqual(pancake_by_name["热水"]["amount"], 130)


if __name__ == "__main__":
    unittest.main(verbosity=2)
