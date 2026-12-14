"""DEV-1-14/15 教学结构、异常追溯与真实源回归。"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etl_paths as paths  # noqa: E402
import howtocook_parser as htc  # noqa: E402


TEACHING_MD = """# 蒜蓉空心菜的做法

## 必备原料和工具

- 空心菜
- 不粘锅

## 计算

- 空心菜 250g

## 操作

### 备菜

1. 空心菜洗净切段。
2. 蒜末拌匀，腌制 10 分钟。

### 炒制

1. 不粘锅烧热，中火翻炒 30 秒。
2. 转小火，加盖焖 2 分钟。

## 附加内容

- 注意及时翻动，否则容易糊底。
- 做法参考：[外部教程](https://example.com/tutorial)。
"""

AMBIGUOUS_MD = """# 歧义菜的做法

## 计算

- 肉 500g

## 操作

1. 大火烧开后转小火，煮 5 分钟。
2. 高压锅煮 20 分钟，普通锅煮 40 分钟。
3. 大火煮 5-10 分钟。
"""

NO_INFERENCE_MD = """# 炒饭的做法

## 必备原料和工具

- 鸡蛋

## 计算

- 鸡蛋 1 个

## 操作

1. 翻炒出锅。
"""


class TeachingContractTests(unittest.TestCase):
    def test_identity_partition_and_explicit_teaching_fields(self):
        record, issues = htc.parse_recipe(TEACHING_MD, "dishes/vegetable_dish/蒜蓉空心菜.md")

        self.assertEqual(record["recipeId"], record["id"])
        self.assertEqual(record["eatMode"], "home_cook")
        self.assertEqual(len(record["steps"]), 4)
        self.assertEqual(record["prepSteps"], ["空心菜洗净切段。", "蒜末拌匀，腌制 10 分钟。"])
        self.assertEqual([step["text"] for step in record["cookSteps"]], [
            "不粘锅烧热，中火翻炒 30 秒。",
            "转小火，加盖焖 2 分钟。",
        ])
        self.assertEqual(record["cookSteps"][0]["heatLevel"], "中火")
        self.assertEqual(record["cookSteps"][0]["durationMin"], 0.5)
        self.assertEqual(record["cookSteps"][0]["durationRaw"], "30 秒")
        self.assertEqual(record["cookSteps"][1]["heatLevel"], "小火")
        self.assertEqual(record["cookSteps"][1]["durationMin"], 2)
        self.assertEqual(record["cookwareHint"], "不粘锅")
        self.assertEqual(record["pitfallTips"], ["注意及时翻动，否则容易糊底。"])
        self.assertNotIn("http", json.dumps(record, ensure_ascii=False))
        self.assertNotIn("Issue", json.dumps(record, ensure_ascii=False))

    def test_heat_matching_uses_longest_unique_term(self):
        text = NO_INFERENCE_MD.replace("1. 翻炒出锅。", "1. 中大火翻炒。\n2. 转中小火收汁。\n3. 微火保温。")
        record, _ = htc.parse_recipe(text, "dishes/staple/炒饭.md")

        self.assertEqual([step["heatLevel"] for step in record["cookSteps"]], ["中大火", "中小火", "微火"])

    def test_ambiguous_heat_and_duration_keep_text_and_source_lines(self):
        record, issues = htc.parse_recipe(AMBIGUOUS_MD, "dishes/meat_dish/歧义菜.md")
        steps = record["cookSteps"]

        self.assertEqual(len(steps), 3)
        self.assertIsNone(steps[0]["heatLevel"])
        self.assertEqual(steps[0]["durationMin"], 5)
        self.assertIsNone(steps[1]["durationMin"])
        self.assertEqual(steps[1]["durationRaw"], "20 分钟；40 分钟")
        self.assertIsNone(steps[2]["durationMin"])
        self.assertEqual(steps[2]["heatLevel"], "大火")
        self.assertEqual(steps[2]["durationRaw"], "5-10 分钟")

        heat = [issue for issue in issues if issue["code"] == "heat_level_ambiguous"]
        duration = [issue for issue in issues if issue["code"] == "duration_ambiguous"]
        self.assertEqual(len(heat), 1)
        self.assertEqual(len(duration), 2)
        self.assertEqual(heat[0]["sourceLine"], 9)
        self.assertEqual({issue["sourceLine"] for issue in duration}, {10, 11})
        self.assertIn("大火烧开后转小火", heat[0]["detail"])
        self.assertIn("高压锅煮 20 分钟", duration[0]["detail"])

    def test_no_cookware_or_tips_are_inferred_from_actions(self):
        record, _ = htc.parse_recipe(NO_INFERENCE_MD, "dishes/staple/炒饭.md")

        self.assertIsNone(record["cookwareHint"])
        self.assertEqual(record["pitfallTips"], [])
        self.assertIsNone(record["cookSteps"][0]["heatLevel"])
        self.assertIsNone(record["cookSteps"][0]["durationMin"])

    def test_empty_steps_produce_empty_teaching_collections(self):
        record, issues = htc.parse_recipe(
            "# 空菜的做法\n\n## 计算\n\n- 水 100g\n\n## 操作\n",
            "dishes/drink/空菜.md",
        )

        self.assertEqual(record["prepSteps"], [])
        self.assertEqual(record["cookSteps"], [])
        self.assertEqual(record["pitfallTips"], [])
        self.assertIn("empty_steps", {issue["code"] for issue in issues})

    def test_same_input_has_stable_identity_and_teaching_output(self):
        first, _ = htc.parse_recipe(TEACHING_MD, "dishes/vegetable_dish/蒜蓉空心菜.md")
        second, _ = htc.parse_recipe(TEACHING_MD, "dishes/vegetable_dish/蒜蓉空心菜.md")

        self.assertEqual(first, second)

    def test_build_dataset_repeats_all_teaching_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            target = root / "dishes" / "vegetable_dish" / "蒜蓉空心菜" / "蒜蓉空心菜.md"
            target.parent.mkdir(parents=True)
            target.write_text(TEACHING_MD, encoding="utf-8")
            out_a = Path(tmp) / "a"
            out_b = Path(tmp) / "b"

            htc.build_dataset(root, out_a, commit="test")
            htc.build_dataset(root, out_b, commit="test")

            for name in (
                "howtocook_recipes.json",
                "howtocook_file_map.json",
                "howtocook_anomalies.json",
                "howtocook_parse_report.json",
                "howtocook_detail_samples.md",
            ):
                self.assertEqual((out_a / name).read_bytes(), (out_b / name).read_bytes(), name)
            self.assertIn("蒜蓉空心菜", (out_a / "howtocook_detail_samples.md").read_text(encoding="utf-8"))
            report = json.loads((out_a / "howtocook_parse_report.json").read_text(encoding="utf-8"))
            coverage = report["teachingCoverage"]
            self.assertEqual(coverage["recipeTotal"], 1)
            self.assertEqual(coverage["recipeLevel"]["recipeId"]["percent"], 100)
            self.assertEqual(coverage["recipeLevel"]["prepSteps"]["percent"], 100)
            self.assertEqual(coverage["stepLevel"]["heatLevel"]["percent"], 100)
            self.assertEqual(coverage["stepLevel"]["durationMin"]["percent"], 100)


@unittest.skipUnless(paths.HOWTOCOOK_DIR.exists(), "HowToCook 源目录不存在")
class TeachingRealSourceTests(unittest.TestCase):
    def _load(self, rel):
        return htc.parse_recipe((paths.HOWTOCOOK_DIR / rel).read_text(encoding="utf-8"), rel)

    def test_blood_duck_keeps_baijiu_and_water_as_separate_ingredients(self):
        record, _ = self._load("dishes/meat_dish/血浆鸭/血浆鸭.md")
        by_name = {item["name"]: item for item in record["ingredients"]}

        self.assertEqual((by_name["高度白酒"]["amount"], by_name["高度白酒"]["unit"]), (50, "ml"))
        self.assertEqual((by_name["水"]["amount"], by_name["水"]["unit"]), (150, "ml"))

    def test_garlic_spinach_real_steps_and_tips(self):
        record, _ = self._load("dishes/vegetable_dish/蒜蓉空心菜/蒜蓉空心菜.md")

        self.assertEqual(len(record["steps"]), 6)
        self.assertEqual(len(record["prepSteps"]), 1)
        self.assertIn("空心菜洗净", record["prepSteps"][0])
        self.assertEqual(len(record["cookSteps"]), 5)
        self.assertEqual(record["cookSteps"][-1]["heatLevel"], "大火")
        self.assertEqual(record["cookSteps"][-1]["durationMin"], 1 / 6)
        self.assertGreaterEqual(len(record["pitfallTips"]), 3)
        self.assertNotIn("http", json.dumps(record, ensure_ascii=False))

    def test_red_braised_pork_preserves_ambiguity_and_explicit_cookware(self):
        record, issues = self._load("dishes/meat_dish/红烧肉/南派红烧肉.md")

        self.assertEqual(len(record["steps"]), 15)
        self.assertIn("砂锅", record["cookwareHint"] or "")
        self.assertTrue(any(
            issue["code"] == "duration_ambiguous" and issue.get("sourceLine") == 54
            for issue in issues
        ))
        self.assertTrue(any("注意" in tip for tip in record["pitfallTips"]))

    def test_noodle_prep_section_does_not_override_cooking_actions(self):
        record, _ = self._load("dishes/staple/豆角焖面/豆角焖面.md")

        self.assertEqual(len(record["steps"]), 20)
        self.assertEqual(len(record["prepSteps"]), 5)
        self.assertEqual(len(record["cookSteps"]), 15)
        self.assertEqual(record["cookSteps"][9]["heatLevel"], "中火")
        self.assertEqual(record["cookSteps"][9]["durationMin"], 5)

    def test_rice_congee_danger_warning_is_a_tip(self):
        record, _ = self._load("dishes/soup/米粥.md")

        self.assertTrue(any("非常危险" in tip for tip in record["pitfallTips"]))

    def test_curry_crab_has_ordered_cook_steps_and_no_external_tips(self):
        record, issues = self._load("dishes/aquatic/咖喱炒蟹.md")

        self.assertEqual(record["prepSteps"], [
            record["steps"][0], record["steps"][1], record["steps"][2],
        ])
        self.assertEqual(len(record["cookSteps"]), 9)
        high_heat = next(step for step in record["cookSteps"] if step["heatLevel"] == "大火")
        self.assertEqual(high_heat["durationMin"], 1 / 6)
        self.assertTrue(any(
            issue["code"] == "duration_ambiguous" and issue.get("sourceLine") == 39
            for issue in issues
        ))
        self.assertFalse(any("做法参考" in tip for tip in record["pitfallTips"]))
        self.assertNotIn("bilibili", json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
