import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etl_paths as paths  # noqa: E402
import stage2a_export as exporter  # noqa: E402


def recipe(recipe_id="htc_a", name="番茄炒蛋", **overrides):
    value = {
        "id": recipe_id,
        "recipeId": recipe_id,
        "eatMode": "home_cook",
        "source": "howtocook",
        "sourceCommit": "58c1b9a",
        "sourcePath": "dishes/vegetable_dish/番茄炒蛋.md",
        "name": name,
        "category": "素菜",
        "cookTimeMin": 15,
        "difficulty": 1,
        "servingsBase": 2,
        "tags": ["下饭"],
        "iconKey": "egg_tomato",
        "ingredients": [
            {
                "name": "番茄",
                "amount": 2,
                "unit": "个",
                "amountRaw": "2 个",
                "note": "",
                "scaledByServings": True,
            }
        ],
        "steps": ["切块。", "炒熟。"],
        "prepSteps": ["切块。"],
        "cookSteps": [{"text": "炒熟。", "heatLevel": "中火", "durationMin": 3, "durationRaw": "3 分钟"}],
        "cookwareHint": "炒锅",
        "pitfallTips": ["先切块。"],
        "images": ["https://example.com/should-not-survive.jpg"],
        "isTemplate": False,
    }
    value.update(overrides)
    return value


class Stage2AExportTests(unittest.TestCase):
    def test_export_filters_templates_and_preserves_detail(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = exporter.build_artifacts([recipe(), recipe("template", "模板", isTemplate=True)], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertEqual(report["recipeCount"], 1)
            self.assertEqual(data[0]["recipeId"], "htc_a")
            self.assertEqual(data[0]["cookSteps"][0]["heatLevel"], "中火")
            self.assertEqual(data[0]["images"], [])

    def test_light_index_has_only_approved_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            exporter.build_artifacts([recipe()], Path(tmp))
            text = (Path(tmp) / "recipes_index.js").read_text(encoding="utf-8")
            self.assertIn("RECIPE_DATA_VERSION", text)
            self.assertNotIn("prepSteps", text)
            self.assertNotIn("amountRaw", text)
            self.assertRegex(text, r'"iconKey"\s*:\s*"egg_tomato"')

    def test_duplicate_recipe_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "recipeId"):
                exporter.build_artifacts([recipe(), recipe(name="重复菜")], Path(tmp))

    def test_empty_cook_steps_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "cookSteps"):
                exporter.build_artifacts([recipe(cookSteps=[], steps=[])], Path(tmp))

    def test_outputs_are_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "a"
            out_b = Path(tmp) / "b"
            exporter.build_artifacts([recipe()], out_a)
            exporter.build_artifacts([recipe()], out_b)
            for name in exporter.ARTIFACT_NAMES:
                self.assertEqual((out_a / name).read_bytes(), (out_b / name).read_bytes(), name)

    def test_report_contains_real_byte_measurements(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = exporter.build_artifacts([recipe()], Path(tmp))
            self.assertEqual(report["uniqueRecipeIds"], 1)
            self.assertGreater(report["lightIndexBytes"], 0)
            self.assertGreater(report["maxDetailBytes"], 0)
            self.assertTrue(report["withinMainPackageBudget"])
            self.assertTrue(report["withinSetDataBudget"])

    def test_development_tags_use_explicit_fields(self):
        record = recipe(
            name="麻辣减脂荞麦面",
            cookTimeMin=10,
            tags=["下饭"],
            servingsRaw="2 个人",
            summary="明确低脂做法",
        )
        with tempfile.TemporaryDirectory() as tmp:
            report = exporter.build_artifacts([record], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertEqual(set(data[0]["tags"]), {"下饭", "简单", "减脂", "两人食"})
            self.assertEqual(data[0]["tags"].count("下饭"), 1)
            self.assertEqual(report["dataVersion"], "howtocook-58c1b9a-dev3")

    def test_two_person_tag_requires_source_servings_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            exporter.build_artifacts([recipe(servingsBase=2, servingsRaw=None)], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertNotIn("两人食", data[0]["tags"])

    def test_text_rules_do_not_infer_diet_or_light_from_category(self):
        with tempfile.TemporaryDirectory() as tmp:
            exporter.build_artifacts([recipe(name="咖喱鸡", category="荤菜", summary="浓郁下饭")], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertNotIn("减脂", data[0]["tags"])
            self.assertNotIn("清淡", data[0]["tags"])
            self.assertIn("下饭", data[0]["tags"])

    def test_registered_text_rules_add_light_and_down_meal_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            exporter.build_artifacts([
                recipe("htc_light", "清蒸鱼", summary=""),
                recipe("htc_rice", "红烧肉", summary=""),
            ], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            by_id = {record["recipeId"]: record for record in data}
            self.assertIn("清淡", by_id["htc_light"]["tags"])
            self.assertIn("下饭", by_id["htc_rice"]["tags"])

    def test_ingredients_get_synonym_norm_name_and_aisle(self):
        record = recipe()
        record["ingredients"] = [
            {"name": "番茄", "amount": 2, "unit": "个", "amountRaw": "2 个"},
            {"name": "细盐", "amount": 2, "unit": "g", "amountRaw": "2g"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            exporter.build_artifacts([record], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertEqual(data[0]["ingredients"][0]["normName"], "西红柿")
            self.assertEqual(data[0]["ingredients"][0]["aisle"], "蔬菜菌菇")
            self.assertEqual(data[0]["ingredients"][1]["normName"], "盐")
            self.assertEqual(data[0]["ingredients"][1]["aisle"], "干货调料")

    def test_unknown_aisle_is_visible_in_report(self):
        record = recipe()
        record["ingredients"] = [{"name": "星舰凝露", "amount": None, "unit": None, "amountRaw": None}]
        with tempfile.TemporaryDirectory() as tmp:
            report = exporter.build_artifacts([record], Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertEqual(data[0]["ingredients"][0]["aisle"], "主食其他")
            self.assertTrue(data[0]["ingredients"][0]["aisleUnknown"])
            self.assertEqual(report["unknownIngredientCount"], 1)
            self.assertEqual(report["unknownIngredients"][0]["name"], "星舰凝露")
            self.assertEqual(report["unknownIngredients"][0]["recipeId"], "htc_a")

    @unittest.skipUnless((paths.ARTIFACTS_DIR / "howtocook_recipes.json").exists(), "HowToCook 产物不存在")
    def test_real_development_dataset_meets_stage2a_budgets(self):
        records = json.loads((paths.ARTIFACTS_DIR / "howtocook_recipes.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            report = exporter.build_artifacts(records, Path(tmp))
            data = json.loads((Path(tmp) / "recipes_dev_import.json").read_text(encoding="utf-8"))
            self.assertEqual(report["recipeCount"], 374)
            self.assertEqual(report["uniqueRecipeIds"], 374)
            self.assertEqual(report["emptyStepRecipes"], 0)
            self.assertEqual(report["externalImageFields"], 0)
            self.assertLessEqual(report["lightIndexBytes"], 60 * 1024)
            self.assertLess(report["maxDetailBytes"], 256 * 1024)
            self.assertGreater(report["tagCoverage"]["简单"]["count"], 0)
            self.assertGreater(report["tagCoverage"]["下饭"]["count"], 0)
            self.assertGreater(report["tagCoverage"]["清淡"]["count"], 0)
            self.assertGreater(report["tagCoverage"]["减脂"]["count"], 0)
            self.assertGreater(report["tagCoverage"]["两人食"]["count"], 0)
            self.assertEqual(report["tagCoverage"]["两人食"]["count"], sum("两人食" in record.get("tags", []) for record in data))
            ingredients = [item for record in data for item in record["ingredients"]]
            self.assertTrue(all(item.get("normName") for item in ingredients))
            self.assertTrue(all(item.get("aisle") for item in ingredients))
            self.assertEqual(report["unknownIngredientCount"], len(report["unknownIngredients"]))


if __name__ == "__main__":
    unittest.main()
