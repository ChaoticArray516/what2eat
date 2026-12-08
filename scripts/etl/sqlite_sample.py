"""源 B（recipe-miniprogram SQLite）只读抽检。

职责边界：
- 只读打开 `recipe.sqlite`（URI mode=ro），不写库、不改源目录。
- 输出 schema、5～10 道代表样本、语料重复度信号。
- 只标“疑似风险”，原创度与文案合规由人工裁定，脚本不代签。
- 样本文件不携带任何图片地址；只保留图片类型判断（本地资源 / 占位图 / 外链）。
"""

import json
import re
import sqlite3
from pathlib import Path

SOURCE_LABEL = "recipe-miniprogram:server/data/recipe.sqlite"
REVIEW_NOTE = "原创度、文案合规与图片版权需人工裁定；脚本仅做结构抽检与疑似风险标记。"

BOILERPLATE_DESCRIPTION = (
    "是一道经典的",
    "是深受欢迎的",
    "是一道.{0,8}的家常菜",
)
ALCOHOL_RE = re.compile(r"料酒|白酒|啤酒|黄酒|米酒")
PICSUM_RE = re.compile(r"picsum", re.IGNORECASE)


def open_readonly(path):
    uri = f"file:{Path(path).as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.text_factory = str
    con.execute("PRAGMA query_only = 1")
    return con


def dump_schema(con):
    tables = []
    for (name,) in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ):
        columns = [
            {
                "name": row[1],
                "type": row[2],
                "notNull": bool(row[3]),
                "default": row[4],
                "primaryKey": bool(row[5]),
            }
            for row in con.execute(f"PRAGMA table_info('{name}')")
        ]
        indexes = [
            {"name": row[1], "unique": bool(row[2]), "columns": []}
            for row in con.execute(f"PRAGMA index_list('{name}')")
        ]
        for index in indexes:
            index["columns"] = [r[2] for r in con.execute(f"PRAGMA index_info('{index['name']}')")]
        row_count = con.execute(f"SELECT COUNT(*) FROM '{name}'").fetchone()[0]
        tables.append({
            "name": name,
            "rowCount": row_count,
            "columns": columns,
            "indexes": indexes,
        })
    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    return {"integrityCheck": integrity, "tables": tables}


def _classify_cover(value):
    if not value:
        return "missing"
    if PICSUM_RE.search(value):
        return "placeholder-picsum"
    if value.startswith("/images/"):
        return "local-bundled-asset"
    if value.startswith("http"):
        return "external-url"
    return "other"


def _pick_ids(con, size):
    picks = []
    queries = [
        ("SELECT id FROM recipes ORDER BY view_count DESC, id ASC LIMIT 2", "high-view"),
        ("SELECT id FROM recipes ORDER BY favorite_count DESC, id ASC LIMIT 2", "high-favorite"),
        ("SELECT id FROM recipes WHERE difficulty <= 2 ORDER BY cook_time ASC, id ASC LIMIT 2", "quick"),
        ("SELECT id FROM recipes ORDER BY cook_time DESC, id ASC LIMIT 2", "slow"),
    ]
    reasons = {}
    for sql, reason in queries:
        for (recipe_id,) in con.execute(sql):
            if recipe_id not in reasons and len(reasons) < size:
                reasons[recipe_id] = reason
                picks.append(recipe_id)
    if len(picks) < size:
        for (recipe_id,) in con.execute("SELECT id FROM recipes ORDER BY id ASC"):
            if recipe_id not in reasons and len(reasons) < size:
                reasons[recipe_id] = "fill"
                picks.append(recipe_id)
            if len(picks) >= size:
                break
    return [(rid, reasons[rid]) for rid in picks]


def _repeated_step_texts(con, min_recipes=5, limit=10):
    rows = con.execute(
        "SELECT description, COUNT(DISTINCT recipe_id) AS n FROM recipe_steps "
        "GROUP BY description HAVING n > ? ORDER BY n DESC, description ASC LIMIT ?",
        (min_recipes, limit),
    ).fetchall()
    return [{"text": text, "recipeCount": count} for text, count in rows]


def _load_quality_report(path):
    if not path or not Path(path).exists():
        return {"available": False}
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        "available": True,
        "auditedAt": payload.get("auditedAt"),
        "totalRecipes": payload.get("totalRecipes"),
        "totalIssues": payload.get("totalIssues"),
        "recipesWithIssues": payload.get("recipesWithIssues"),
        "imageNote": payload.get("imageNote"),
        "summary": payload.get("summary", {}),
    }


def _alcohol_recipe_count(con, in_steps=False):
    keywords = ("料酒", "白酒", "啤酒", "黄酒", "米酒")
    if in_steps:
        clause = " OR ".join(f"description LIKE '%{k}%'" for k in keywords)
        return con.execute(
            f"SELECT COUNT(DISTINCT recipe_id) FROM recipe_steps WHERE {clause}"
        ).fetchone()[0]
    clause = " OR ".join(
        [f"description LIKE '%{k}%'" for k in keywords] + [f"tips LIKE '%{k}%'" for k in keywords]
    )
    return con.execute(f"SELECT COUNT(*) FROM recipes WHERE {clause}").fetchone()[0]


def _step_image_stats(con):
    total = picsum = other = 0
    for (url,) in con.execute("SELECT image_url FROM recipe_steps"):
        total += 1
        if not url:
            continue
        if PICSUM_RE.search(url):
            picsum += 1
        else:
            other += 1
    return {
        "totalSteps": total,
        "picsumPlaceholders": picsum,
        "otherUrls": other,
        "missing": total - picsum - other,
    }


def corpus_signals(con, quality_report_path=None):
    total_recipes = con.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
    total_ingredients = con.execute("SELECT COUNT(*) FROM recipe_ingredients").fetchone()[0]
    vague = con.execute("SELECT COUNT(*) FROM recipe_ingredients WHERE amount = '适量'").fetchone()[0]
    total_steps = con.execute("SELECT COUNT(*) FROM recipe_steps").fetchone()[0]
    distinct_steps = con.execute("SELECT COUNT(DISTINCT description) FROM recipe_steps").fetchone()[0]

    steps_per_recipe = {
        str(count): recipes
        for count, recipes in con.execute(
            "SELECT n, COUNT(*) FROM (SELECT COUNT(*) AS n FROM recipe_steps GROUP BY recipe_id) GROUP BY n ORDER BY n"
        )
    }
    ingredients_per_recipe = {
        str(count): recipes
        for count, recipes in con.execute(
            "SELECT n, COUNT(*) FROM (SELECT COUNT(*) AS n FROM recipe_ingredients GROUP BY recipe_id) GROUP BY n ORDER BY n"
        )
    }
    cuisines = {
        name: count
        for name, count in con.execute(
            "SELECT cuisine_type, COUNT(*) FROM recipes GROUP BY cuisine_type ORDER BY COUNT(*) DESC, cuisine_type"
        )
    }

    openers = {pattern: 0 for pattern in BOILERPLATE_DESCRIPTION}
    for (description,) in con.execute("SELECT description FROM recipes"):
        text = description or ""
        for pattern in BOILERPLATE_DESCRIPTION:
            if re.search(pattern, text):
                openers[pattern] += 1

    alcohol = _alcohol_recipe_count(con)
    overnight = con.execute(
        "SELECT COUNT(DISTINCT recipe_id) FROM recipe_steps WHERE description LIKE '%隔夜%'"
    ).fetchone()[0]

    return {
        "totalRecipes": total_recipes,
        "totalIngredients": total_ingredients,
        "totalSteps": total_steps,
        "distinctStepTexts": distinct_steps,
        "vagueAmountCount": vague,
        "vagueAmountRatio": round(vague / total_ingredients, 4) if total_ingredients else None,
        "stepsPerRecipe": steps_per_recipe,
        "ingredientsPerRecipe": ingredients_per_recipe,
        "cuisines": cuisines,
        "descriptionBoilerplateCounts": openers,
        "alcoholKeywordRecipes": alcohol,
        "alcoholStepMentionRecipes": _alcohol_recipe_count(con, in_steps=True),
        "overnightStepRecipes": overnight,
        "stepImageStats": _step_image_stats(con),
        "repeatedStepTextsTop": _repeated_step_texts(con),
        "qualityReport": _load_quality_report(quality_report_path),
    }


def _fetch_recipe(con, recipe_id, reason, repeated_texts):
    row = con.execute(
        "SELECT id, name, cover_image, description, cuisine_type, taste, cooking_method, "
        "difficulty, prep_time, cook_time, servings, calories, tips, view_count, favorite_count "
        "FROM recipes WHERE id = ?",
        (recipe_id,),
    ).fetchone()
    (rid, name, cover, description, cuisine, taste, method, difficulty,
     prep_time, cook_time, servings, calories, tips, views, favorites) = row

    ingredients = []
    for ing_name, amount, unit, is_main, group in con.execute(
        "SELECT i.name, ri.amount, ri.unit, ri.is_main, i.category "
        "FROM recipe_ingredients ri JOIN ingredients i ON i.id = ri.ingredient_id "
        "WHERE ri.recipe_id = ? ORDER BY ri.is_main DESC, ri.id ASC",
        (recipe_id,),
    ):
        ingredients.append({
            "name": ing_name,
            "amountRaw": amount,
            "unit": unit or "",
            "isMain": bool(is_main),
            "sourceCategory": group,
        })

    steps = []
    step_images_picsum = 0
    step_images_other = 0
    for number, text, image_url in con.execute(
        "SELECT step_number, description, image_url FROM recipe_steps "
        "WHERE recipe_id = ? ORDER BY step_number ASC",
        (recipe_id,),
    ):
        steps.append({"number": number, "text": text})
        if image_url:
            if PICSUM_RE.search(image_url):
                step_images_picsum += 1
            else:
                step_images_other += 1

    flags = []
    cover_kind = _classify_cover(cover)
    if step_images_picsum:
        flags.append("placeholder_step_image")
    if step_images_other:
        flags.append("step_image_url")
    if cover_kind == "placeholder-picsum":
        flags.append("placeholder_cover_image")
    elif cover_kind == "external-url":
        flags.append("external_cover_url")
    elif cover_kind == "local-bundled-asset":
        flags.append("bundled_asset_cover")

    body = " ".join([description or "", tips or ""] + [s["text"] for s in steps])
    if any(re.search(pattern, description or "") for pattern in BOILERPLATE_DESCRIPTION):
        flags.append("template_description")
    if ingredients:
        vague_ratio = sum(1 for i in ingredients if i["amountRaw"] == "适量") / len(ingredients)
        if vague_ratio > 0.5:
            flags.append("vague_amounts_dominant")
    repeated = {item["text"] for item in repeated_texts}
    if any(s["text"] in repeated for s in steps):
        flags.append("repeated_step_text")
    if favorites > views:
        flags.append("engagement_inversion")
    if ALCOHOL_RE.search(body):
        flags.append("alcohol_keyword")
    if calories == 0:
        flags.append("calories_zero")
    if 9 <= len(ingredients) <= 10 and 6 <= len(steps) <= 7:
        flags.append("uniform_structure")

    return {
        "sourceId": rid,
        "source": SOURCE_LABEL,
        "selectionReason": reason,
        "name": name,
        "cuisineType": cuisine,
        "taste": taste,
        "cookingMethod": method,
        "difficulty": difficulty,
        "prepTimeMin": prep_time,
        "cookTimeMin": cook_time,
        "servingsBase": servings,
        "caloriesKcal": calories,
        "coverImageKind": cover_kind,
        "description": description,
        "tips": tips,
        "ingredients": ingredients,
        "steps": steps,
        "stepImageKinds": {"placeholder": step_images_picsum, "other": step_images_other},
        "riskFlags": flags,
        "humanReviewRequired": True,
        "reviewNote": REVIEW_NOTE,
    }


def _write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _render_markdown(samples, signals):
    lines = [
        "# 源 B（recipe-miniprogram SQLite）抽检样本",
        "",
        "> 只读抽检。脚本不判断原创度，`riskFlags` 仅为疑似风险，需人工逐条裁定。",
        "> 图片只记录类型，不保留原始地址；样本不用于线上展示。",
        "",
        f"- 源：`{SOURCE_LABEL}`",
        f"- 样本数：{len(samples)}",
        f"- 全库菜谱：{signals['totalRecipes']}；配料关系：{signals['totalIngredients']}；步骤：{signals['totalSteps']}",
        f"- `amount='适量'` 占比：{signals['vagueAmountRatio']:.2%}",
        "",
        "## 样本清单",
        "",
        "| 源ID | 菜名 | 抽检理由 | 难度 | 耗时(分) | 配料 | 步骤 | 图片类型 | 疑似风险 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in samples:
        lines.append(
            f"| {s['sourceId']} | {s['name']} | {s['selectionReason']} | {s['difficulty']} | "
            f"{s['cookTimeMin']} | {len(s['ingredients'])} | {len(s['steps'])} | "
            f"{s['coverImageKind']} | {', '.join(s['riskFlags']) or '-'} |"
        )

    for s in samples:
        lines += [
            "",
            f"## {s['sourceId']} · {s['name']}",
            "",
            f"- 抽检理由：{s['selectionReason']}",
            f"- 菜系/口味/做法：{s['cuisineType']} / {s['taste']} / {s['cookingMethod']}",
            f"- 难度/备料/烹饪/份数/热量：{s['difficulty']} / {s['prepTimeMin']} 分 / "
            f"{s['cookTimeMin']} 分 / {s['servingsBase']} 人 / {s['caloriesKcal']} 大卡",
            f"- 图片类型：{s['coverImageKind']}",
            f"- 疑似风险：{', '.join(s['riskFlags']) or '无'}",
            "",
            "描述：",
            "",
            f"> {s['description']}",
            "",
            "配料：",
            "",
            "| 名称 | 用量原文 | 单位 | 主料 | 源分类 |",
            "|---|---|---|---|---|",
        ]
        for ing in s["ingredients"]:
            lines.append(
                f"| {ing['name']} | {ing['amountRaw']} | {ing['unit']} | "
                f"{'是' if ing['isMain'] else '否'} | {ing['sourceCategory']} |"
            )
        lines += ["", "步骤：", ""]
        for step in s["steps"]:
            lines.append(f"{step['number']}. {step['text']}")
        if s["tips"]:
            lines += ["", "小贴士：", "", f"> {s['tips']}"]
    lines.append("")
    return "\n".join(lines)


def build_artifacts(SQLITE_SOURCE, out_dir, sample_size=8, quality_report_path=None):
    con = open_readonly(SQLITE_SOURCE)
    try:
        schema = dump_schema(con)
        signals = corpus_signals(con, quality_report_path)
        samples = [
            _fetch_recipe(con, recipe_id, reason, signals["repeatedStepTextsTop"])
            for recipe_id, reason in _pick_ids(con, sample_size)
        ]
    finally:
        con.close()

    out_dir = Path(out_dir)
    _write_json(out_dir / "sqlite_schema.json", schema)
    _write_json(out_dir / "sqlite_sample_recipes.json", samples)
    _write_json(out_dir / "sqlite_corpus_signals.json", signals)
    (out_dir / "sqlite_sample_recipes.md").write_text(
        _render_markdown(samples, signals), encoding="utf-8"
    )

    return {
        "sampleCount": len(samples),
        "sampleIds": [s["sourceId"] for s in samples],
        "totalRecipes": signals["totalRecipes"],
        "vagueAmountRatio": signals["vagueAmountRatio"],
        "integrityCheck": schema["integrityCheck"],
        "artifacts": [
            "sqlite_schema.json",
            "sqlite_sample_recipes.json",
            "sqlite_sample_recipes.md",
            "sqlite_corpus_signals.json",
        ],
    }
