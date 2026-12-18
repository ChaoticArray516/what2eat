"""Stage 2A 开发菜谱分发产物；不替代正式 Gate 1a 清洗库。"""

import copy
import json
import re
from pathlib import Path

ARTIFACT_NAMES = ("recipes_dev_import.json", "recipes_index.js", "stage2a_data_report.json")
INDEX_FIELDS = ("id", "name", "eatMode", "category", "cookTimeMin", "difficulty", "tags", "iconKey")
LIGHT_INDEX_LIMIT = 60 * 1024
DETAIL_LIMIT = 256 * 1024
TAG_RULES = (
    ("减脂", ("减脂", "低脂", "低卡")),
    ("下饭", ("下饭", "红烧", "鱼香", "麻婆", "回锅", "卤", "小炒", "辣椒", "辣子", "麻辣")),
    ("清淡", ("清淡", "清蒸", "白灼", "凉拌", "清汤", "粥")),
)
SYNONYM_MAP = {
    "番茄": "西红柿",
    "食盐": "盐",
    "细盐": "盐",
    "蒜瓣": "大蒜",
    "大蒜头": "大蒜",
    "小葱": "葱",
    "香葱": "葱",
    "生姜": "姜",
    "老姜": "姜",
    "生抽酱油": "生抽",
}
AISLE_RULES = (
    ("干货调料", ("盐", "食用油", "用油", "酱油", "生抽", "老抽", "醋", "糖", "料酒", "胡椒", "花椒", "八角", "香叶", "淀粉", "咖喱", "香料", "调料", "酱汁", "蚝油", "豆瓣酱")),
    ("肉禽蛋奶", ("肉", "鸡", "鸭", "鱼", "虾", "蟹", "蛋", "牛", "羊", "猪", "排骨", "火腿", "培根", "牛奶", "奶酪", "奶油", "腊肠", "香肠", "培根", "鳝", "鲈鱼")),
    ("蔬菜菌菇", ("菜", "葱", "姜", "蒜", "番茄", "西红柿", "土豆", "萝卜", "菌", "菇", "椒", "洋葱", "芹菜", "黄瓜", "莴笋", "空心菜", "茄子", "豆角", "豆腐", "南瓜", "冬瓜", "玉米", "木耳", "香菇", "莲藕")),
    ("主食其他", ("米", "面", "饭", "粥", "面包", "馒头", "饺", "馄饨", "饼", "年糕", "燕麦", "面条", "米粉", "粉丝")),
)


def development_aisle(name):
    for aisle, markers in AISLE_RULES:
        if any(marker in name for marker in markers):
            return aisle, False
    return "主食其他", True


def normalize_ingredients(record):
    for ingredient in record.get("ingredients") or []:
        name = str(ingredient.get("name") or "")
        ingredient["normName"] = SYNONYM_MAP.get(name, name)
        aisle, unknown = development_aisle(ingredient["normName"])
        ingredient["aisle"] = aisle
        if unknown:
            ingredient["aisleUnknown"] = True


def development_tags(record):
    tags = list(dict.fromkeys(record.get("tags") or []))
    text = str(record.get("name") or "") + "\n" + str(record.get("summary") or "")
    cook_time = record.get("cookTimeMin")
    if isinstance(cook_time, (int, float)) and 1 <= cook_time <= 15:
        tags.append("简单")
    for tag, markers in TAG_RULES:
        if any(marker in text for marker in markers):
            tags.append(tag)
    servings_raw = str(record.get("servingsRaw") or "")
    if re.search(r"(?:2\s*(?:个?人|人份|份)|两个人|两人)", servings_raw):
        tags.append("两人食")
    return list(dict.fromkeys(tags))


def _write_json(path, payload, *, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    separators = (",", ":") if compact else None
    indent = None if compact else 2
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=indent, separators=separators) + "\n", encoding="utf-8")


def build_artifacts(records, out_dir):
    out_dir = Path(out_dir)
    usable = [copy.deepcopy(record) for record in records if not record.get("isTemplate")]
    usable.sort(key=lambda record: str(record.get("recipeId") or ""))

    ids = [str(record.get("recipeId") or "") for record in usable]
    if any(not recipe_id for recipe_id in ids):
        raise ValueError("开发菜谱缺少 recipeId")
    if len(set(ids)) != len(ids):
        raise ValueError("开发菜谱存在重复 recipeId")
    if any(not record.get("cookSteps") for record in usable):
        raise ValueError("开发菜谱存在空 cookSteps")

    for record in usable:
        record["images"] = []
        record["tags"] = development_tags(record)
        normalize_ingredients(record)

    index = [
        {
            "id": record["recipeId"],
            "name": record.get("name") or "",
            "eatMode": record.get("eatMode") or "home_cook",
            "category": record.get("category") or "",
            "cookTimeMin": record.get("cookTimeMin"),
            "difficulty": record.get("difficulty"),
            "tags": list(record.get("tags") or []),
            "iconKey": record.get("iconKey") or "",
        }
        for record in usable
    ]
    commits = sorted({str(record.get("sourceCommit") or "unknown") for record in usable})
    data_version = "howtocook-" + "-".join(commits) + "-dev3"
    index_text = (
        'const RECIPE_DATA_VERSION = ' + json.dumps(data_version, ensure_ascii=False) + '\n'
        + 'const RECIPE_INDEX = '
        + json.dumps(index, ensure_ascii=False, separators=(",", ":"))
        + '\n\nmodule.exports = { RECIPE_DATA_VERSION, RECIPE_INDEX }\n'
    )

    _write_json(out_dir / "recipes_dev_import.json", usable)
    (out_dir / "recipes_index.js").write_text(index_text, encoding="utf-8")
    light_index_bytes = len(index_text.encode("utf-8"))
    detail_sizes = [len(json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) for record in usable]
    tag_counts = {
        tag: {
            "count": sum(tag in record["tags"] for record in usable),
            "percent": round(sum(tag in record["tags"] for record in usable) * 100 / len(usable), 2) if usable else 0,
        }
        for tag in ("简单", "减脂", "下饭", "清淡", "两人食")
    }
    unknown_ingredients = sorted([
        {
            "recipeId": record["recipeId"],
            "sourcePath": record.get("sourcePath") or "",
            "name": ingredient.get("name") or "",
        }
        for record in usable
        for ingredient in record.get("ingredients") or []
        if ingredient.get("aisleUnknown")
    ], key=lambda item: (item["recipeId"], item["name"]))
    report = {
        "kind": "stage2a_development_distribution",
        "dataVersion": data_version,
        "recipeCount": len(usable),
        "uniqueRecipeIds": len(set(ids)),
        "emptyStepRecipes": 0,
        "externalImageFields": sum(1 for record in usable if record["images"]),
        "lightIndexBytes": light_index_bytes,
        "lightIndexLimitBytes": LIGHT_INDEX_LIMIT,
        "maxDetailBytes": max(detail_sizes, default=0),
        "setDataBudgetBytes": DETAIL_LIMIT,
        "withinMainPackageBudget": light_index_bytes <= LIGHT_INDEX_LIMIT,
        "withinSetDataBudget": all(size < DETAIL_LIMIT for size in detail_sizes),
        "tagCoverage": tag_counts,
        "recipesWithoutTags": sum(not record["tags"] for record in usable),
        "unknownIngredientCount": len(unknown_ingredients),
        "unknownIngredients": unknown_ingredients,
        "pendingFields": [],
        "developmentTagsAreRuleDerived": True,
        "developmentNormalizationRequiresReview": True,
        "formalRecipesClean": False,
    }
    _write_json(out_dir / "stage2a_data_report.json", report)
    return report
