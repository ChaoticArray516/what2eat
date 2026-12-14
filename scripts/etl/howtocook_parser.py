"""HowToCook Markdown → 规范化菜谱 JSON。

设计约束（见 prompts/chat/02_stage1_recipe_etl.md 与 workspace/AGENTS.md）：
- 只读源目录，不下载图片，输出不携带任何图片地址或外链。
- 同一输入必须产出同一字节输出：不写时间戳，不用随机数，排序稳定。
- 无法可靠解析的字段置 null 并写入异常报告；不猜测、不代签原创度。
- normName / aisle / tags 属于后续 DEV-1-06/07/09，本脚本不伪造。
"""

import hashlib
import json
import re
from pathlib import Path

SOURCE_NAME = "howtocook"
SOURCE_LICENSE = "Unlicense"

# 目录 → 粗分类。契约只给了 5 个示例标签，这里按源目录给出可核验的一级分类，
# 最终标签体系由 Gate 1a 裁决；映射集中在此处，改动有单一入口。
CATEGORY_MAP = {
    "meat_dish": "荤菜",
    "vegetable_dish": "素菜",
    "aquatic": "水产",
    "soup": "汤羹",
    "staple": "主食",
    "breakfast": "早餐",
    "dessert": "甜点",
    "drink": "饮品",
    "condiment": "调料",
    "semi-finished": "半成品",
    "template": "模板",
}

# 契约 difficulty 为 1-3，源头是 1-5 星。映射固定且保留原始星数。
DIFFICULTY_MAP = {1: 1, 2: 1, 3: 2, 4: 3, 5: 3}

UNIT_ALIASES = {
    "克": "g", "公克": "g", "千克": "kg", "公斤": "kg",
    "毫升": "ml", "ml": "ml", "mL": "ml", "ML": "ml",
    "升": "L", "l": "L", "L": "L",
    "大勺": "汤匙", "小勺": "茶匙", "cup": "杯",
}

UNITS_MASS = {"g", "kg", "mg", "斤", "两"}
UNITS_VOLUME = {"ml", "L", "汤匙", "茶匙", "杯", "勺", "碗"}
UNITS_COUNT = {
    "个", "只", "根", "片", "段", "瓣", "颗", "粒", "枚", "条", "张", "块",
    "把", "撮", "滴", "支", "束", "包", "袋", "瓶", "罐", "盒", "听", "卷",
    "串", "扎", "盘", "朵", "叶", "圈", "棵", "小块", "大块", "份", "头", "珠", "节",
}
UNITS_OTHER = {"cm", "厘米", "mm"}
ALLOWED_UNITS = UNITS_MASS | UNITS_VOLUME | UNITS_COUNT | UNITS_OTHER

CN_NUM = {
    "零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "半": 0.5,
}
VAGUE_TERMS = (
    "适量", "少许", "少量", "若干", "一些", "按需", "随意", "酌情",
    "根据口味加", "根据口味", "按口味", "依口味", "按照个人口味", "根据个人口味",
)

RANGE_CLASS = "[-–—~〜～至到－]"
UNIT_CLASS = (
    "厘米|千克|毫升|汤匙|茶匙|小块|大块|kg|mg|ml|cm|mm|g|L|克|升|个|只|根|片|段|"
    "瓣|颗|粒|枚|条|张|块|把|撮|滴|支|束|包|袋|瓶|罐|盒|听|卷|串|扎|盘|朵|叶|圈|"
    "棵|头|珠|节|份|斤|两|勺|杯|碗|株"
)
PREP_WORDS = (
    "切段", "切片", "切块", "切丝", "切丁", "切末", "拍散", "拍碎", "拍扁",
    "洗净", "去皮", "去籽", "去仔", "剁成", "剁碎", "剁好", "改刀", "解冻",
    "沥干", "控干", "泡发", "备用", "待用", "带皮", "去皮", "去骨", "去壳",
)
FUNCTION_NAMES = {
    "约", "大约", "大概", "约莫", "左右", "以上", "以下", "适量", "若干",
    "其他", "其余", "可选", "切", "剁", "拍", "洗", "去", "煮", "蒸", "炒", "焖", "料",
}
CONDITIONAL_PREFIXES = ("如果", "若", "或者", "亦可", "也可")
NAME_MAX_LEN = 14

DESCRIPTOR_STARTS = (
    "直径", "半径", "厚度", "长度", "宽度", "高度", "容量", "体积", "质量",
    "数量", "总量", "原则", "比例", "时间", "重量", "总数",
)
PROSE_MARKERS = (
    "建议", "新手", "道理", "最多", "至少", "个人口味", "个人经验", "根据", "如果",
    "可以", "需要", "不放", "不要", "不用", "即可", "然后", "否则", "不然", "注意",
    "原则", "足够", "的时候", "此时", "其中", "之间", "选择", "忽略", "相当", "差不",
    "每颗", "每个", "每只", "每份", "±", "——", "皆可", "均可",
    "参考", "总计", "合计", "共计", "分别", "每平匙", "指甲盖", "成熟", "果实",
    "通常", "来说", "使用", "调整", "准备", "版本", "分量", "支撑", "灵魂", "等",
    "触及", "食指", "指节",
    "单人", "双人", "接受度", "基于", "二次", "用量", "选一",
    "可按", "可再", "可准备", "自行", "向下取整", "混合后共",
    "好丽友", "缺水", "换算", "含有", "及其", "预估", "不同", "品牌", "不限",
    "可有", "取决于", "单个",
)
PROSE_TAIL_MARKERS = (
    "市场价", "价格", "建议", "根据", "大概", "约", "左右", "之间", "选择",
    "或者", "或", "可", "需要", "按照", "差不多",
)
SALVAGE_BLOCKED_PREFIXES = ("和", "与", "及", "或", "而", "但", "以", "最", "需", "可", "根", "如", "若", "当")
SALVAGE_BLOCKED_TAILS = {
    "时候", "地方", "部分", "上面", "下面", "以上", "以下", "情况", "类型",
    "种类", "数量", "重量", "体积", "容量", "质量", "比例",
}
GROUP_HEADINGS = {
    "调味料", "调料", "配料", "小料", "辅料", "主料", "食材", "原料", "材料", "料汁",
    "必备", "炒料", "腌料", "酱料", "底料", "佐料", "配菜", "全香料",
}
CATEGORY_NAMES = {"蔬菜", "香料", "肉类", "海鲜", "主食", "配菜", "豆制品", "菌菇"}
PROSE_BLOCK_HEADINGS = ("计量说明", "用量说明", "说明", "备注", "备注说明", "提示", "注意", "小贴士")
NOTE_SEGMENT_HINTS = (
    "参考", "总计", "合计", "共约", "共", "每个", "每颗", "每只", "每份", "分别",
    "约", "左右", "建议", "比例", "约为", "差不多", "共计",
)
VULGAR_FRACTIONS = {
    "½": 0.5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 0.25, "¾": 0.75, "⅕": 0.2, "⅖": 0.4,
    "⅗": 0.6, "⅘": 0.8, "⅙": 1 / 6, "⅚": 5 / 6, "⅛": 0.125, "⅜": 0.375,
    "⅝": 0.625, "⅞": 0.875, "⅐": 1 / 7, "⅑": 1 / 9, "⅒": 0.1,
}
COMPARISON_CHARS = "≥≤＞＜<>≈"

IMAGE_MD_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
IMAGE_HTML_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
LINK_MD_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
URL_RE = re.compile(r"https?://\S+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
SEPARATORS = " \t，,、:：;；=*"
TRAILING_PUNCT = "。．.，,；;：:、 \t"

BULLET_RE = re.compile(r"^(?P<indent>[ \t]*)(?:[-*+]|(?P<num>\d+)[.)])\s+(?P<text>.*)$")

QUANTITY_VAL = r"(?:\d+(?:\.\d+)?|十[一二三四五六七八九]?|[零一二两三四五六七八九十]|半)"
QUANTITY_RE = re.compile(
    rf"(?:大约|约|大概)?\s*(?P<val>{QUANTITY_VAL})"
    rf"(?:\s*(?P<sep>{RANGE_CLASS})\s*(?P<val2>{QUANTITY_VAL}))?"
    rf"\s*(?P<unit>[A-Za-z\u4e00-\u9fff%]{{0,4}})?\s*(?P<per>/人)?"
)

LEADING_QUANTITY_RE = re.compile(
    rf"^(?P<val>\d+(?:\.\d+)?)(?:\s*(?P<sep>{RANGE_CLASS})\s*(?P<val2>\d+(?:\.\d+)?))?"
    r"\s*(?P<tail>.+)$"
)

DURATION_RE = re.compile(    r"(?P<val>\d+(?:\.\d+)?|十[一二三四五六七八九]?|[零一二两三四五六七八九十]|半)"
    rf"\s*(?:{RANGE_CLASS}\s*(?P<val2>\d+(?:\.\d+)?|[零一二两三四五六七八九十]))?"
    r"\s*(?P<unit>分钟|小时|钟头)"
)
TOTAL_TIME_HINTS = ("全程", "总共", "一共", "总计", "合计", "大约需要", "大约只需", "预计", "耗时", "从备菜")

HEAT_RE = re.compile(r"中大火|中小火|大火|中火|小火|微火")
STEP_DURATION_RE = re.compile(
    r"(?P<val>\d+(?:\.\d+)?|十[一二三四五六七八九]?|[零一二两三四五六七八九十]|半)"
    rf"(?:\s*(?P<sep>{RANGE_CLASS})\s*(?P<val2>\d+(?:\.\d+)?|[零一二两三四五六七八九十]))?"
    r"\s*(?P<unit>秒钟|秒|分钟|小时|钟头)"
)
DURATION_CONDITION_RE = re.compile(r"如果|若|或者|或|每隔|分别")
PREP_SECTION_RE = re.compile(r"备菜|预处理|准备|腌制")
PREP_SECTION_ACTION_RE = re.compile(r"备用|待用|混合|分离|浸泡|冷藏|发酵|和面|擀|搅拌|称重")
PREP_ACTION_RE = re.compile(
    r"切段|切片|切块|切丝|切丁|切末|切碎|切成|拍散|拍碎|拍裂|拍扁|洗净|去皮|"
    r"去籽|去骨|去壳|剁成|剁碎|改刀|解冻|沥干|控干|泡发|腌制|拌匀|预备包"
)
COOK_ACTION_RE = re.compile(
    r"焯水|预热|下锅|起锅|翻炒|爆炒|煸炒|煎|炸|煮|蒸|烤|烧|焖|炖|熬|加热|收汁|出锅|出炉|保温"
)
COOKWARE_RE = re.compile(
    r"空气炸锅|不粘锅|平底锅|高压锅|电饭煲|电饭锅|电饼铛|微波炉|烤箱|"
    r"炒锅|煎锅|汤锅|蒸锅|炖锅|奶锅|砂锅|铝锅"
)
TIP_RE = re.compile(r"注意|否则|不然|防止|避免|切记|不要|不可|容易|(?<!不)粘锅|糊底|去腥|油温|危险|飞溅|烫手|漫出")
TIP_SKIP_RE = re.compile(r"Issue|Pull request|遵循本指南|做法参考")

DETAIL_SAMPLE_PATHS = (
    "dishes/vegetable_dish/蒜蓉空心菜/蒜蓉空心菜.md",
    "dishes/meat_dish/红烧肉/南派红烧肉.md",
    "dishes/aquatic/咖喱炒蟹.md",
    "dishes/meat_dish/血浆鸭/血浆鸭.md",
    "dishes/staple/米饭/电饭煲蒸米饭.md",
    "dishes/drink/柠檬水/柠檬水.md",
    "dishes/dessert/戚风蛋糕/戚风蛋糕.md",
    "dishes/soup/米粥.md",
)

SERVINGS_RE = re.compile(r"(\d+)\s*(?:[-–—~〜至]\s*(\d+))?\s*个?\s*人")
STAR_RE = re.compile(r"预估烹饪难度\s*[:：]\s*(★+)")
CALORIE_RE = re.compile(r"预估卡路里\s*[:：]\s*(\d+)")


# ---------------------------------------------------------------- 文本清洗

def strip_markup(text):
    """剥离图片与链接，返回 (文本, 计数)。图片不保留任何地址。"""
    counters = {"image_removed": 0, "external_link_removed": 0}

    def _image(match):
        counters["image_removed"] += 1
        return ""

    text = IMAGE_MD_RE.sub(_image, text)
    text = IMAGE_HTML_RE.sub(_image, text)

    def _link(match):
        counters["external_link_removed"] += 1
        return match.group(1)

    text = LINK_MD_RE.sub(_link, text)

    def _url(match):
        counters["external_link_removed"] += 1
        return ""

    text = URL_RE.sub(_url, text)
    return text, counters


def strip_emphasis(text):
    return text.replace("**", "").replace("__", "").replace("`", "")


def norm_name(name):
    return re.sub(r"[\s\u3000·・,，。.、（）()\[\]【】!！?？:：;；'\"“”‘’\-—_/]+", "", name).casefold()


# ---------------------------------------------------------------- 结构解析

def split_sections(text):
    """返回 (title, preamble, {h2: body}, {h2: 首个正文字行号})。"""
    title = None
    preamble = []
    sections = {}
    starts = {}
    current = None
    buf = []
    heading_line = 0

    def flush():
        if current is None:
            return
        body = "\n".join(buf)
        blank = 0
        for line in buf:
            if line.strip():
                break
            blank += 1
        starts.setdefault(current, heading_line + 1 + blank)
        sections[current] = (sections.get(current, "") + "\n" + body).strip("\n")

    for index, line in enumerate(text.splitlines()):
        h1 = re.match(r"^#\s+(.+?)\s*$", line)
        h2 = re.match(r"^##\s+(.+?)\s*$", line)
        if h1 and title is None:
            title = h1.group(1)
            continue
        if h2:
            flush()
            current = h2.group(1).strip()
            heading_line = index + 1
            buf = []
            continue
        if current is None:
            preamble.append(line)
        else:
            buf.append(line)
    flush()
    return title, preamble, sections, starts


def _to_number(token):
    token = token.strip()
    if not token:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", token):
        return float(token)
    if token in CN_NUM:
        return float(CN_NUM[token])
    m = re.fullmatch(r"十([一二三四五六七八九])", token)
    if m:
        return float(10 + CN_NUM[m.group(1)])
    return None


def _tidy(value: float):
    return int(value) if float(value).is_integer() else value


def _normalize_unit(unit):
    return UNIT_ALIASES.get(unit, UNIT_ALIASES.get(unit.lower(), unit))


def _resolve_unit(unit_raw):
    """把“瓣大蒜”“小片”“斤多”拆成规范单位 + 残余文本。"""
    if not unit_raw:
        return None, "", True
    norm = _normalize_unit(unit_raw)
    if norm in ALLOWED_UNITS:
        return norm, "", True
    if norm[:1] in ("小", "大") and _normalize_unit(norm[1:]) in ALLOWED_UNITS:
        return _normalize_unit(norm[1:]), "", True
    for size in (2, 1):
        head = _normalize_unit(norm[:size])
        if head in ALLOWED_UNITS:
            return head, norm[size:], True
    return None, "", False


def _parse_leading_quantity(working):
    """处理“数量在前、名称在后”的写法：1 盒内脂豆腐 / 20-30g 五花肉。"""
    match = LEADING_QUANTITY_RE.match(working)
    if not match:
        return None
    tail = match.group("tail")
    per_tail = re.match(r"^(?P<unit>[A-Za-z\u4e00-\u9fff%]{1,4})\s*/(?P<who>[男女]?人)(?:份)?\s*$", tail)
    if per_tail and _normalize_unit(per_tail.group("unit")) in ALLOWED_UNITS:
        number = _to_number(match.group("val"))
        second = _to_number(match.group("val2")) if match.group("val2") else None
        if second is not None:
            number = max(number, second)
        return {
            "name": "",
            "amount": _tidy(number),
            "unit": _normalize_unit(per_tail.group("unit")),
            "amountRaw": working[: match.end()].strip(),
            "note": "",
            "flags": ["per_serving"],
        }
    for size in (2, 1):
        head = tail[:size]
        if len(head) == size and _normalize_unit(head) in ALLOWED_UNITS:
            name = tail[size:].strip(TRAILING_PUNCT + SEPARATORS)
            if not name or _is_unusable_name(name):
                return None
            number = _to_number(match.group("val"))
            second = _to_number(match.group("val2")) if match.group("val2") else None
            if second is not None:
                number = max(number, second)
            name_start = len(working) - len(tail) + size
            return {
                "name": name,
                "amount": _tidy(number),
                "unit": _normalize_unit(head),
                "amountRaw": working[:name_start].strip(),
                "note": "",
                "flags": [],
            }
    return None


def _split_outside_parens(text):
    """按逗号切分，括号内的逗号不切。"""
    parts = []
    buf = []
    depth = 0
    for ch in text:
        if ch in "（(":
            depth += 1
            buf.append(ch)
        elif ch in "）)":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch in "，," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf).strip())
    return [part for part in parts if part]


def _extract_parens(text):
    """剥离括号内容到 notes；括号不配对时，未闭合部分整体作为 note。"""
    notes = []
    out = []
    inner = []
    depth = 0
    for ch in text:
        if ch in "（(":
            if depth == 0:
                inner = []
            depth += 1
            continue
        if ch in "）)":
            if depth > 0:
                depth -= 1
                if depth == 0:
                    note = "".join(inner).strip(" ，,。；;")
                    if note:
                        notes.append(note)
                continue
            continue
        if depth > 0:
            inner.append(ch)
        else:
            out.append(ch)
    if depth > 0:
        note = "".join(inner).strip(" ，,。；;")
        if note:
            notes.append(note)
    return "".join(out).strip(), notes


def _fmt_number(value):
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _strip_multiplier(text):
    """剥离尾随倍数：* 2 人 / ×2 份 / * 份数。"""
    match = re.search(r"\s*[*×]\s*(份数|\d+(?:\.\d+)?\s*(?:人份|人|份|次))\s*$", text)
    if not match:
        return text, None
    return text[: match.start()].strip(), f"×{match.group(1).strip()}"


def _normalize_quantity_expr(text):
    """分数、加和归一：1/4 → 0.25；2 1/2 → 2.5；⅛ → 0.125；10 + 25 ml → 35 ml。"""
    def mixed_vulgar(match):
        return _fmt_number(int(match.group(1)) + VULGAR_FRACTIONS[match.group(2)])

    text = re.sub(r"(\d+)\s*([½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞⅐⅑⅒])", mixed_vulgar, text)
    for char, value in VULGAR_FRACTIONS.items():
        text = text.replace(char, f" {_fmt_number(value)} ")

    def mixed(match):
        whole, num, den = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if den == 0:
            return match.group(0)
        return _fmt_number(whole + num / den)

    text = re.sub(r"(?<![\d/])(\d+)\s+(\d+)\s*/\s*(\d+)(?![\d/])", mixed, text)

    def fraction(match):
        num, den = int(match.group(1)), int(match.group(2))
        if den == 0:
            return match.group(0)
        return _fmt_number(num / den)

    text = re.sub(r"(?<![\d/])(\d+)\s*/\s*(\d+)(?![\d/])", fraction, text)

    # 5g-10g → 5-10 g：单位写在两段之间时，把单位移到后面
    text = re.sub(
        rf"(\d+(?:\.\d+)?)\s*([A-Za-z\u4e00-\u9fff]{{1,3}})\s*{RANGE_CLASS}\s*"
        rf"(\d+(?:\.\d+)?)\s*\2",
        r"\1-\3 \2",
        text,
    )

    def plus(match):
        left, right = float(match.group("a")), float(match.group("b"))
        unit_left = match.group("ua") or ""
        unit_right = match.group("ub") or ""
        if unit_left and unit_right and _normalize_unit(unit_left) != _normalize_unit(unit_right):
            return match.group(0)
        unit = unit_left or unit_right
        total = _fmt_number(left + right)
        return f"{total} {unit}" if unit else total

    text = re.sub(
        rf"(?P<a>\d+(?:\.\d+)?)\s*(?P<ua>{UNIT_CLASS})?\s*[+＋]\s*"
        rf"(?P<b>\d+(?:\.\d+)?)\s*(?P<ub>{UNIT_CLASS})?",
        plus,
        text,
    )
    return text


PREP_VERBS = "切|剁|拍|洗|去|改刀|解冻|沥|控干|泡发|腌制|拌匀|备用|待用"
PREP_ONLY_TAIL_RE = re.compile(rf"\s+(?:{PREP_VERBS})[^，,。]{{0,12}}$")
PREP_QTY_TAIL_RE = re.compile(
    rf"\s+(?:(?:\d+(?:\.\d+)?|[一二两三四五六七八九十]+)\s*(?:{UNIT_CLASS})?\s*)"
    rf"(?:{PREP_VERBS})[^，,。]{{0,12}}$"
)


def _strip_prep_tail(text):
    """剥离“切段备用 / 1 根备用 / 拍散备用”等加工注记。"""
    notes = []
    while True:
        match = PREP_ONLY_TAIL_RE.search(text)
        if not match or match.start() == 0:
            break
        notes.insert(0, match.group(0).strip())
        text = text[: match.start()].strip()
    match = PREP_QTY_TAIL_RE.search(text)
    if match and match.start() > 0:
        head = text[: match.start()].strip()
        if head and QUANTITY_RE.search(head):
            notes.insert(0, match.group(0).strip())
            text = head
    return text, notes


def _is_note_tail(tail):
    text = tail.strip()
    if not text:
        return True
    if len(text) > 24:
        return False
    if re.search(r"[。；，,]", text):
        return False
    if not re.search(r"\d", text):
        return True
    # 带数字但明显是行情/说明（“市场价大概 40~45 一斤”）时，作为 note 保留
    return any(marker in text for marker in PROSE_TAIL_MARKERS)


NAME_SUFFIX_RE = re.compile(
    r"(?:的用量为|的用量|用量为|用量|的总量|总量|的份量|份量|的量|的数量|数量|"
    r"克数|数|的数|的家庭|的质量|的容量|容量|量)$"
)
LEADING_VERB_RE = re.compile(r"^(?:可以加入|可加入|可以放入|可以|加入|放入|再加|需要|建议|取|准备|备好)\s*")
NAME_XN_RE = re.compile(r"\s+[xX*×]\s*\d+(?:\.\d+)?$")
PER_PIECE_NAME_RE = re.compile(r"\s*每个[^\s]{1,4}$")
PER_PERSON_NAME_RE = re.compile(r"/[男女]?人(?:份)?$")


def _clean_name(name):
    """清理配料名里的数量残片、括号、注记后缀。"""
    fragments = []
    text = name.strip().strip(" 　、,，;；:：")
    text = re.sub(r"[🌀-🫿☀-➿️]", "", text)
    text = re.sub(r"^[^\w一-鿿]+", "", text)
    text = re.sub(r"^(?:大约|约莫|约|的)", "", text)
    text = re.sub(rf"^[一二两三四五六七八九十]+\s*(?:{'|'.join(sorted(UNITS_COUNT))})(?=..)", "", text)
    text = re.sub(r"(?:二|三|任)选一$", "", text)

    for pattern in (NAME_XN_RE, PER_PIECE_NAME_RE, PER_PERSON_NAME_RE):
        match = pattern.search(text)
        if match:
            fragments.append(match.group(0).strip())
            text = text[: match.start()].strip()

    def _frag(match):
        fragments.append(match.group(0).strip())
        return " "

    text = re.sub(rf"\d+(?:\.\d+)?\s*(?:{UNIT_CLASS})", _frag, text)
    text = re.sub(r"\s+\d+(?:\.\d+)?$", " ", text)
    text = re.sub(r"[（()）\[\]【】]", " ", text)
    text = re.sub(r"(?:的质量|的容量|的数量|的用量)\s*[A-Za-z][A-Za-z0-9]*$", "", text)
    text = re.sub(r"(?:长的|长)$", "", text.rstrip())
    text = re.sub(r"(?:也行|也可以)$", "", text.rstrip())
    text = re.sub(r"(?:混合后)?共$", "", text.rstrip())
    text = re.sub(r"(?:或|等)其他.*$", "", text).strip()
    text = re.sub(r"[—–].*$", "", text).strip()
    text = text.rstrip("*＊ ").strip()
    for _ in range(3):
        trimmed = NAME_SUFFIX_RE.sub("", text.rstrip())
        if trimmed == text:
            break
        text = trimmed
    for suffix in ("约", "各"):
        if text.endswith(suffix) and len(text) > 1:
            text = text[:-1]
    packaging = re.search(r"(?:[一二两三四五六七八九十]|\d+)\s*(?:包|袋|盒|罐|瓶|听|卷)$", text)
    if packaging and packaging.start() >= 2:
        fragments.append(packaging.group(0))
        text = text[: packaging.start()].strip()
    text = re.sub(r"\s+", " ", text).strip(" 　、,，;；:：")
    return text, [frag for frag in fragments if frag]


PURE_QUANTITY_NAME_RE = re.compile(
    rf"^(?:[一二两三四五六七八九十半]+|\d+(?:\.\d+)?)\s*(?:{UNIT_CLASS})?$"
)


def _is_unusable_name(name):
    if name == "高度白酒":
        return False
    if not name:
        return True
    if name in FUNCTION_NAMES:
        return True
    if not re.search(r"[一-鿿A-Za-z]", name):
        return True
    if len(name) > NAME_MAX_LEN:
        return True
    if PURE_QUANTITY_NAME_RE.match(name):
        return True
    if re.match(r"^\d+\s*人", name) or re.search(r"人\s*\d+\s*顿", name):
        return True
    if name.endswith("的") or name.endswith("是") or name.endswith("在"):
        return True
    if name.startswith(("作为", "其他", "淹过", "一般", "以", "从", "用", "将", "把", "按", "依", "据")):
        return True
    if name.startswith(("各", "第", "其中", "分别", "如", "若", "另", "尽量", "为")):
        return True
    if name == "调":
        return True
    if name.startswith("可") and len(name) >= 3 and not name.startswith(("可乐", "可可")):
        return True
    if name.startswith(DESCRIPTOR_STARTS):
        return True
    if name.endswith(("类", "材料", "食材", "原料", "工具")):
        return True
    if "时间" in name:
        return True
    if "的" in name and (len(name) > 8 or any(marker in name for marker in PROSE_MARKERS)):
        return True
    if any(marker in name for marker in PROSE_MARKERS):
        return True
    return bool(re.search(r"[。；，,:：*×=]", name))


def _is_annotation(name):
    if not name:
        return False
    if name in FUNCTION_NAMES:
        return True
    return any(name.endswith(word) for word in PREP_WORDS) or name.endswith("即可")


def _make(name, amount, unit, amount_raw, notes, flags, scaled, reject=None, salvaged=False):
    return {
        "name": name,
        "amount": amount,
        "unit": unit,
        "amountRaw": amount_raw,
        "note": "；".join(note for note in notes if note),
        "flags": list(flags),
        "scaledByServings": bool(scaled),
        "reject": reject,
        "salvaged": bool(salvaged),
    }


def _finish(name, amount, unit, amount_raw, notes, flags, scaled):
    reject = None
    if "的" in name:
        tail = name.rsplit("的", 1)[1].strip()
        if tail in SALVAGE_BLOCKED_TAILS:
            tail = ""
        if tail and "的" not in tail and not _is_unusable_name(tail):
            inner = parse_quantity(tail)
            if not inner["reject"]:
                return _make(
                    inner["name"] or tail,
                    inner["amount"] if inner["amount"] is not None else amount,
                    inner["unit"] if inner["amount"] is not None else unit,
                    inner["amountRaw"] if inner["amount"] is not None else amount_raw,
                    notes + [name], sorted(set(flags) | set(inner["flags"])), scaled, salvaged=True,
                )
    if _is_unusable_name(name):
        if " " in name:
            head, rest = name.split(" ", 1)
            if (
                head
                and 1 <= len(head) <= 4
                and re.fullmatch(r"[\u4e00-\u9fff]+", head)
                and not _is_unusable_name(head)
                and not head.startswith(SALVAGE_BLOCKED_PREFIXES)
                and any(marker in rest for marker in PROSE_MARKERS)
            ):
                # “鱼 建议新手以…”：保住主料主体，数量留空，散文进 note
                return _make(head, None, None, None, notes + [name], list(flags), scaled, salvaged=True)
        reject = "identity_lost" if not re.search(r"[\u4e00-\u9fffA-Za-z]", name) else "unparsed"
    return _make(name, amount, unit, amount_raw, notes, flags, scaled, reject)


def _parse_formula(working, notes, scaled):
    lhs, rhs = working.split("=", 1)
    lhs, rhs = lhs.strip(), rhs.strip()
    lhs_name, fragments = _clean_name(lhs)
    notes = list(notes) + fragments

    if lhs and "=" not in lhs:
        lhs_parsed = parse_quantity(lhs)
        if lhs_parsed["amount"] is not None and not lhs_parsed["name"]:
            # 1 汤匙 = 15ml，属单位换算定义，不是配料
            return _make("", None, None, None, notes, [], scaled, reject="unit_conversion")

    if rhs and "=" not in rhs and not re.search(r"[*×]", rhs):
        rhs_parsed = parse_quantity(rhs)
        descriptive = re.search(r"对应|等于|按照|根据|每|总量|体积", rhs)
        if rhs_parsed["amount"] is not None and not descriptive and len(rhs_parsed["name"]) <= 6:
            # 清水 = 50g / 葱 = 一根大葱：右侧是定义，可直接采用
            extra = [rhs_parsed["name"]] if rhs_parsed["name"] else []
            return _finish(
                lhs_name,
                rhs_parsed["amount"],
                rhs_parsed["unit"],
                rhs_parsed["amountRaw"],
                notes + extra,
                [],
                scaled,
            )

    return _finish(lhs_name, None, None, None, notes + [f"公式：{rhs}"], ["formula_amount"], scaled)


def parse_quantity(text):
    """解析“名称 + 数量”行。返回单个候选，不保证一定可用。"""
    raw = text.strip()
    working, paren_notes = _extract_parens(raw)
    working = working.strip(TRAILING_PUNCT + SEPARATORS + "、")
    notes = list(paren_notes)

    working = re.sub(rf"\s*[{COMPARISON_CHARS}]\s*", " ", working)

    head_sentence, sep, extra_sentence = working.partition("。")
    if sep and extra_sentence.strip():
        notes.append(extra_sentence.strip())
        working = head_sentence.strip()

    working, multiplier = _strip_multiplier(working)
    scaled = multiplier is not None
    if multiplier:
        notes.append(multiplier)

    annotation = re.search(r"[。；;]?\s*[*＊]?\s*(?:注|备注)[：:]\s*(.+)$", working)
    if annotation:
        notes.append(annotation.group(1).strip().strip("*＊"))
        working = working[: annotation.start()].strip(" 。；;")

    verb = LEADING_VERB_RE.match(working)
    if verb and verb.end() < len(working):
        notes.append(working[: verb.end()].strip())
        working = working[verb.end():].strip()

    ratio = re.match(r"^(\d+(?:\.\d+)?)\s*[:：]\s*(\d+(?:\.\d+)?)\s+(.+)$", working)
    if ratio:
        notes.append(f"比例 {ratio.group(1)}:{ratio.group(2)}")
        working = ratio.group(3).strip()

    temperature = re.match(r"^(\d+(?:\.\d+)?)\s*(?:°\s*([CFcf])|℃)\s+(.+)$", working)
    if temperature:
        scale = (temperature.group(2) or "C").upper()
        notes.append(f"{temperature.group(1)}°{scale}")
        working = temperature.group(3).strip()

    colon = re.match(r"^(.{1,12}?)[：:]\s*(.+)$", working)
    if colon and ":" not in colon.group(2) and "：" not in colon.group(2):
        left = colon.group(1).strip()
        right = colon.group(2).strip()
        right = re.sub(r"^(?:总量|总重|共计|共|大约|约)\s*", "", right).strip() or colon.group(2).strip()
        right = right.strip(TRAILING_PUNCT + " ")
        if left in GROUP_HEADINGS:
            notes.append(left)
            working = right
        elif STARTS_WITH_QUANTITY_RE.match(right):
            inner = parse_quantity(right)
            if inner["amount"] is not None:
                left_parsed = parse_quantity(left)
                left_name = left_parsed["name"] if left_parsed["name"] else left
                left_notes = [part for part in left_parsed["note"].split("；") if part]
                if left_parsed["amountRaw"]:
                    left_notes.append(left_parsed["amountRaw"])
                extra = [inner["name"]] if inner["name"] else []
                inner_notes = [part for part in inner["note"].split("；") if part]
                return _finish(left_name, inner["amount"], inner["unit"], inner["amountRaw"],
                               notes + left_notes + extra + inner_notes, inner["flags"], scaled)
        elif _is_unusable_name(left):
            # “可选：罗勒碎”这类前缀是分组/说明词，名称取右侧
            notes.append(left)
            working = right
        elif re.search(r"[，,]", right):
            notes.append(right)
            working = left
        elif QUANTITY_WITH_UNIT_RE.search(right):
            notes.append(left)
            working = right
        else:
            notes.append(right)
            working = left

    if working.startswith(CONDITIONAL_PREFIXES):
        # “如果 *面条* 选择了*挂面*：150g”属条件分支，不是独立食材行
        return _make(working, None, None, None, notes, [], scaled, reject="unparsed")

    if "=" in working:
        return _parse_formula(working, notes, scaled)

    working = _normalize_quantity_expr(working)
    working = re.sub(r"\s+", " ", working).strip()

    for term in VAGUE_TERMS:
        if working.endswith(term):
            name, fragments = _clean_name(working[: -len(term)])
            notes.extend(fragments)
            return _finish(name, None, None, term, notes, ["amount_vague"], scaled)

    working, prep_notes = _strip_prep_tail(working)
    notes.extend(prep_notes)

    leading = _parse_leading_quantity(working)
    if leading:
        name, fragments = _clean_name(leading["name"])
        notes.extend(fragments)
        return _finish(name, leading["amount"], leading["unit"], leading["amountRaw"],
                       notes, leading.get("flags", []), scaled)

    candidates = []
    for pos in range(len(working)):
        match = QUANTITY_RE.match(working, pos)
        if not match:
            continue
        tail = working[match.end():]
        approx = tail.startswith("多")
        if approx:
            tail = tail[1:]
        if tail and not _is_note_tail(tail):
            continue
        token = match.group(0)
        token_start = match.start() + (len(token) - len(token.lstrip()))
        value = match.group("val")
        is_digits = bool(re.fullmatch(r"\d+(?:\.\d+)?", value))
        separated = token_start == 0 or working[token_start - 1] in SEPARATORS
        unit_probe = (match.group("unit") or "").strip()
        resolved = _resolve_unit(unit_probe)[2] if unit_probe else True
        if not separated and not is_digits and not resolved:
            # 例如“小五花肉”：五 是菜名的一部分，不是数量
            continue
        if match.start() == 0 and not resolved:
            # “十三香…”被当成“十 + 三香的”：无名称前缀且单位不可解，放弃该候选
            continue
        if not unit_probe and not separated:
            # “二选一”末尾的 一 不是数量
            continue
        raw_tail = ("多" + tail) if approx else tail
        unit_norm = _resolve_unit(unit_probe)[0] if unit_probe else ""
        is_length = 1 if unit_norm in ("厘米", "cm", "mm") else 0
        candidates.append((0 if resolved else 1, is_length, match.start(), match, raw_tail))

    if not candidates:
        name, fragments = _clean_name(working)
        notes.extend(fragments)
        if name and paren_notes:
            for note in paren_notes:
                for piece in _split_outside_parens(note):
                    if "=" in piece:
                        continue
                    probe = parse_quantity(piece)
                    if probe["amount"] is not None and not probe["name"]:
                        return _finish(
                            name, probe["amount"], probe["unit"], piece.strip(),
                            notes, ["amount_from_note"], scaled,
                        )
        return _finish(name, None, None, None, notes, [], scaled)

    _, _, _, candidate, tail = min(candidates, key=lambda item: (item[0], item[1], item[2]))
    tail_text = tail.strip()
    if tail_text:
        notes.append(tail_text)
    name = working[: candidate.start()].strip(TRAILING_PUNCT + SEPARATORS)
    qty_raw = working[candidate.start(): candidate.end()].strip()
    number = _to_number(candidate.group("val"))
    second = _to_number(candidate.group("val2")) if candidate.group("val2") else None
    unit_raw = (candidate.group("unit") or "").strip()
    per_serving = bool(candidate.group("per"))

    if re.search(r"/[一二三四五六七八九十\d]+人$", unit_raw):
        unit_raw = re.sub(r"/[一二三四五六七八九十\d]+人$", "", unit_raw)
        per_serving = True
    elif unit_raw.endswith("/per"):
        unit_raw = unit_raw[:-4]
        per_serving = True
    elif unit_raw.endswith("/人"):
        unit_raw = unit_raw[:-2]
        per_serving = True
    elif re.search(r"/[^/]{1,3}人$", unit_raw):
        unit_raw = re.sub(r"/[^/]{1,3}人$", "", unit_raw)
        per_serving = True

    name, fragments = _clean_name(name)
    notes.extend(fragments)
    if name and name[-1] in "零一二两三四五六七八九十" and re.fullmatch(
        r"[零一二两三四五六七八九十]", candidate.group("val") or ""
    ):
        notes.append(f"{name[-1]}～{candidate.group('val')}")
        name = name[:-1]

    if not name and unit_raw and _resolve_unit(unit_raw)[2] is False:
        # “五花肉条”这类纯名称被误当成“五 + 花肉条”，按名称处理
        return _finish(working, None, None, None, notes, [], scaled)

    if second is not None:
        number = max(number, second)

    half = False
    if unit_raw.endswith("半") and _normalize_unit(unit_raw[:-1]) in ALLOWED_UNITS:
        unit_raw = _normalize_unit(unit_raw[:-1])
        half = True

    unit, remainder, unit_ok = _resolve_unit(unit_raw)
    if working.startswith(("和", "与", "及", "或", "但", "而")) and (tail.strip() or remainder):
        # “和味精一个道理”：连词开头且数量后还有文字，属散文从句
        return _make(working, None, None, None, notes, [], scaled, reject="unparsed")
    if name.endswith("的") and (remainder or tail_text):
        # “未过期的一袋速冻水饺”：的 字前是修饰语，名称在数量之后
        candidate_name, extra = _clean_name(remainder + (tail_text or ""))
        notes.extend(extra)
        if candidate_name and not _is_unusable_name(candidate_name):
            notes.append(name)
            name = candidate_name
            remainder = ""
            tail_text = ""

    if _is_unusable_name(name) and tail_text.startswith("的"):
        # “100ml 的米”：数量后的“的X”才是食材
        candidate_name, extra = _clean_name(tail_text[1:])
        notes.extend(extra)
        if candidate_name and not _is_unusable_name(candidate_name):
            notes.append(name)
            name = candidate_name
            tail_text = ""

    if remainder:
        if name:
            notes.append(remainder)
        else:
            name = remainder + (tail_text or "")
            tail_text = ""

    if not name and tail_text:
        # 数量在前、名称在后：一袋速冻水饺 / 一袋速冻水 + 饺
        candidate_name, extra = _clean_name(tail_text)
        notes.extend(extra)
        if (
            candidate_name
            and len(candidate_name) <= 8
            and re.fullmatch(r"[\u4e00-\u9fff（）()]+", candidate_name)
            and not candidate_name.startswith(("的", "地", "得"))
            and not _is_unusable_name(candidate_name)
        ):
            name = candidate_name

    flags = []
    if unit and re.search(r"[零一二两三四五六七八九十]", unit):
        flags.append("amount_vague")

    if not unit_raw:
        flags.append("amount_unit_missing")
        unit = None
    elif not unit_ok:
        flags.append("abnormal_unit")
        unit = unit_raw

    if half:
        number = (number or 0) + 0.5

    if "amount_vague" in flags or "abnormal_unit" in flags or not unit:
        return _finish(name, None, unit, qty_raw, notes, flags, scaled)

    if per_serving:
        flags.append("per_serving")

    return _finish(name, _tidy(number), unit, qty_raw, notes, flags, scaled)


NOTE_HINTS = ("约", "共", "总计", "合计", "每", "单个", "去壳", "若", "参考", "左右", "以上", "以下", "大概")


QUANTITY_WITH_UNIT_RE = re.compile(rf"\d+(?:\.\d+)?\s*(?:{UNIT_CLASS})")

STARTS_WITH_QUANTITY_RE = re.compile(
    rf"^(?:大约|约|大概)?\s*(?:\d+(?:\.\d+)?|[一二两三四五六七八九十半]+)"
    rf"(?:\s*{RANGE_CLASS}\s*(?:\d+(?:\.\d+)?|[一二两三四五六七八九十半]+))?\s*(?:{UNIT_CLASS})"
)


def _split_enumeration(text):
    """顿号枚举：带数量的逐项拆分；全为短中文名的纯枚举也拆分。"""
    if "、" not in text:
        return [text]
    pieces = [piece.strip() for piece in text.split("、") if piece.strip()]
    if len(pieces) < 2:
        return [text]
    with_quantity = sum(1 for piece in pieces if QUANTITY_WITH_UNIT_RE.search(piece))
    if with_quantity >= 1:
        return pieces
    cleaned = [_extract_parens(piece)[0] or piece for piece in pieces]
    if all(
        len(c) <= 8 and not re.search(r"\d", c) and re.fullmatch(r"[\u4e00-\u9fff/]+", c)
        for c in cleaned
    ):
        return pieces
    return [text]


def _split_or_names(item):
    """A或B / A or B（无量）拆成两条；带量时保持整体，避免重复计量。"""
    name = item.get("name") or ""
    if item.get("amount") is not None:
        return [item]
    if "或" in name:
        parts = [piece.strip() for piece in re.split(r"或者|或", name) if piece.strip()]
        parts = [re.sub(r"^者\s*", "", piece).strip() for piece in parts]
        parts = [piece for piece in parts if piece]
    elif " or " in name:
        parts = [piece.strip() for piece in name.split(" or ") if piece.strip()]
    else:
        return [item]
    if len(parts) < 2 or not all(len(piece) >= 2 and not _is_unusable_name(piece) for piece in parts):
        return [item]
    return [{**item, "name": piece} for piece in parts]


def _split_alternatives(text):
    """斜杠并列（干木耳: 20g / 湿木耳: 120g）：两侧都有量时才拆。"""
    if "/" not in text:
        return [text]
    pieces = [piece.strip() for piece in text.split("/") if piece.strip()]
    if len(pieces) < 2:
        return [text]
    with_quantity = sum(1 for piece in pieces if QUANTITY_WITH_UNIT_RE.search(piece))
    if with_quantity >= 2:
        return pieces
    cleaned = [_extract_parens(piece)[0] or piece for piece in pieces]
    if len(cleaned) == 2 and all(
        len(c) <= 8 and not re.search(r"\d", c) and re.fullmatch(r"[\u4e00-\u9fff]+", c)
        for c in cleaned
    ) and any(not _is_unusable_name(c) for c in cleaned):
        return pieces
    return [text]


RATIO_LINE_RE = re.compile(
    r"^(?P<lhs>[^=]+?)\s*=\s*(?P<ratio>\d+(?:\.\d+)?(?:\s*[:：]\s*\d+(?:\.\d+)?)+)\s*$"
)


def _parse_ratio_line(text):
    """酱油 : 醋 : 油泼辣子 = 3 : 2 : 2 → 三条 null 配料 + 比例 note。"""
    match = RATIO_LINE_RE.match(_extract_parens(text.strip())[0])
    if not match:
        return None
    names = [piece.strip() for piece in re.split(r"[:：]", match.group("lhs")) if piece.strip()]
    values = [piece.strip() for piece in re.split(r"[:：]", match.group("ratio")) if piece.strip()]
    if len(names) < 2 or len(names) != len(values):
        return None
    cleaned = []
    for name in names:
        fixed, _ = _clean_name(name)
        if not fixed or _is_unusable_name(fixed):
            return None
        cleaned.append(fixed)
    compact = ":".join(values)
    return [
        {
            "name": name,
            "amount": None,
            "unit": None,
            "amountRaw": None,
            "note": f"比例 {compact}",
            "flags": ["ratio_amount"],
            "scaledByServings": False,
            "reject": None,
            "salvaged": False,
        }
        for name in cleaned
    ]


def _keep_line_whole(text):
    """公式行里的逗号属于公式内容，不参与拆分。"""
    if "=" not in text:
        return False
    commas = [index for index in (text.find("，"), text.find(",")) if index >= 0]
    first_comma = min(commas) if commas else -1
    return first_comma < 0 or text.find("=") < first_comma


ANNOTATION_LINE_RE = re.compile(r"^(?:注|备注|说明|提示)[：:]")

PROCESSING_VERB_CHARS = "切磨掰剁拍洗去泡沥焯剥削擦压捣搅"
PROCESSING_TAIL_CHARS = "蒜葱姜成至到开碎片块丝丁末段条半净干水皮壳骨籽核蒂须后发去掉少许一下小朵薄细极滚花刀缝蓉泥为"
PROCESSING_PHRASE_RE = re.compile(
    rf"^(?:者)?[{PROCESSING_VERB_CHARS}][{PROCESSING_TAIL_CHARS}]*$"
)
PROCESSING_FOOD_EXCEPTIONS = {
    "泡椒", "泡姜", "泡面", "泡打粉", "剁椒", "去壳核桃", "去心莲子",
    "切面", "切丝芒果干", "切丝柳橙干",
}
SHAPE_NOTE_RE = re.compile(r"^(?:条|片|块|丝|丁|粒|末)状$")
PROSE_SEGMENT_PREFIXES = (
    "如果", "建议", "正常", "看个人", "不放", "最多", "过来人", "然后",
    "以正常", "根据", "最好", "尽量", "实际", "消耗", "会少于", "此数值",
    "注意", "以下", "不然", "否则", "若要", "若", "可以加入", "可加入",
    "可放", "可选", "需要", "大约", "约",
)
# “面团（封锅口用）”这类工艺辅料：无量且说明是封口/压重时，不进配料。
PROCESS_NOTE_RE = re.compile(r"封锅口|封住锅口|封口用|压重物|重物压")


def _split_plus_compound(text):
    """`藏红花 0.5g + 温牛奶 30ml` 形式的双食材复合项；括号内与纯加和数量不拆。"""
    depth = 0
    separator = None
    for index, ch in enumerate(text):
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        elif depth == 0 and ch == "+" and index > 0 and text[index - 1].isspace() and text[index + 1:index + 2].isspace():
            separator = index
            break
    if separator is None:
        return [text]
    pieces = [piece.strip() for piece in re.split(r"\s+\+\s+", text) if piece.strip()]
    if len(pieces) < 2:
        return [text]
    if all(
        QUANTITY_WITH_UNIT_RE.search(piece) and re.search(r"[\u4e00-\u9fff]", piece)
        for piece in pieces
    ):
        return pieces
    return [text]


def _is_processing_phrase(text):
    probe = re.sub(r"[（(][^（）()]*[）)]", "", text).strip(" 　。；;")
    probe = probe.strip()
    if not probe or probe in PROCESSING_FOOD_EXCEPTIONS:
        return False
    if PROCESSING_PHRASE_RE.fullmatch(probe) or SHAPE_NOTE_RE.fullmatch(probe):
        return True
    alternatives = [piece.strip().lstrip("者").strip() for piece in re.split(r"或者|或", probe)]
    return len(alternatives) > 1 and all(
        piece and PROCESSING_PHRASE_RE.fullmatch(piece) for piece in alternatives
    )


def _is_note_segment(text):
    """逗号后的加工/食用说明：并入上一条 note，不产出配料。"""
    probe = re.sub(r"[（(][^（）()]*[）)]", "", text).strip(" 　。；;")
    if not probe:
        return False
    if probe in PROCESSING_FOOD_EXCEPTIONS:
        return False
    if _is_processing_phrase(probe):
        return True
    quantity_split = re.match(r"^(.+?)(?:约|大约|大概)?\s*\d", probe)
    if quantity_split and _is_processing_phrase(quantity_split.group(1)):
        return True
    if any(probe.startswith(prefix) for prefix in PROSE_SEGMENT_PREFIXES):
        return True
    return len(probe) >= 8 and bool(re.search(r"实际|消耗量|会少于|此数值|经验|道理", probe))


def parse_quantity_items(text):
    """一格里可能写了多份原料，或“主料 + 说明 + 备用用量”的复合写法。"""
    if ANNOTATION_LINE_RE.match(text.strip()):
        return [_make(text.strip(), None, None, None, [], [], False, reject="unparsed")]
    ratio_items = _parse_ratio_line(text)
    if ratio_items:
        return ratio_items

    if _keep_line_whole(text):
        return [parse_quantity(text)]

    raw_parts = []
    for part in _split_outside_parens(text):
        raw_parts.extend(_split_plus_compound(part))

    parts = []
    note_parts = []
    enumeration = False
    for index, part in enumerate(raw_parts):
        if index > 0 and _is_note_segment(part):
            note_parts.append(part)
            continue
        enumerated = _split_enumeration(part)
        if len(enumerated) > 1:
            enumeration = True
        for piece in enumerated:
            parts.extend(_split_alternatives(piece))
    if len(parts) < 2 and not note_parts:
        return _split_or_names(parse_quantity(text))
    if not parts:
        return [_finish(text.strip(), None, None, None, note_parts, [], False)]

    parsed = [(part, parse_quantity(part)) for part in parts]
    expanded = []
    for part, item in parsed:
        alternatives = _split_or_names(item)
        for index, candidate in enumerate(alternatives):
            expanded.append((part if index == 0 else candidate["name"], candidate))
    parsed = expanded
    if not note_parts and all(
        item["amount"] is None and item["name"] and not item["reject"]
        and not _is_annotation(item["name"])
        for _, item in parsed
    ):
        return [{**item, "fromEnumeration": True} for _, item in parsed]
    head_part, head = parsed[0]
    named = []
    fragments = []
    plain_names = []

    for index in range(1, len(parsed)):
        part, item = parsed[index]
        next_item = parsed[index + 1][1] if index + 1 < len(parsed) else None
        if item["amount"] is not None and re.search(r"共|合计|总量|总重", part):
            # “混合后共 ¼ cup”：数量归主料，文字进 note
            fragments.append((part, item))
            note_parts.append(part)
            continue
        if item["reject"] == "unparsed" or _is_annotation(item["name"]):
            note_parts.append(part)
            continue
        if item["amount"] is not None and item["name"] and not item["reject"]:
            named.append(item)
            continue
        if item["amount"] is not None:
            fragments.append((part, item))
            continue
        if item["name"]:
            if next_item is not None and next_item["amount"] is not None and not next_item["name"]:
                # “青葱，葱白，25g”：紧挨数量的名称是限定语
                note_parts.append(item["name"])
            else:
                plain_names.append(item["name"])

    if plain_names:
        named.extend({"name": name, "amount": None, "unit": None, "amountRaw": None,
                      "note": "", "flags": [], "scaledByServings": False,
                      "reject": None, "salvaged": False} for name in plain_names)
        plain_names = []

    if named:
        result = []
        if head["name"] and not head["reject"]:
            if head["amount"] is None and fragments:
                part, fragment = fragments.pop(0)
                head = {**head, "amount": fragment["amount"], "unit": fragment["unit"], "amountRaw": part.strip()}
            result.append(head)
        else:
            note_parts.append(head_part)
        result.extend(named)
        if note_parts:
            merged = [result[0]["note"]] + note_parts if result[0]["note"] else note_parts
            result[0]["note"] = "；".join(part for part in merged if part)
        return result

    if head["reject"]:
        return [head]

    if head["amount"] is None and fragments:
        part, fragment = fragments[-1]
        note_parts = [earlier for earlier, _ in fragments[:-1]] + note_parts
        head = {**head, "amount": fragment["amount"], "unit": fragment["unit"],
                "amountRaw": fragment["amountRaw"] or part.strip()}

    merged_notes = [head["note"]] + note_parts if head["note"] else note_parts
    return [{**head, "note": "；".join(part for part in merged_notes if part)}]


def _bullet_items(body, line_offset=0):
    items = []
    for index, line in enumerate(body.splitlines()):
        match = BULLET_RE.match(line)
        if not match:
            continue
        items.append({
            "indent": len(match.group("indent").expandtabs(4)),
            "text": strip_emphasis(match.group("text")).strip(),
            "line": line_offset + index if line_offset else None,
        })
    return items


EQUIPMENT_TOKENS = (
    "锅", "刀", "铲", "勺", "板", "机", "炉", "纸", "膜", "刷", "剪", "模",
    "杖", "筛", "杯", "碗", "盘", "盆", "筷", "签", "手套", "温度计", "秤",
    "笊篱", "蒸屉", "量勺", "保鲜袋", "夹子", "刮刀", "裱花", "壶", "瓶",
    "秒表", "计时器", "厨房秤", "滤网", "漏网", "保鲜盒", "锡纸", "油纸",
    "煲", "容器", "玻璃", "陶瓷", "密封", "不粘", "铁锅", "炒勺", "锅铲",
    "箱", "称", "搅拌器", "筛网", "网筛", "披萨石", "烘焙纸",
    "碟", "蒸架", "纱布", "保鲜膜", "擀面杖", "臼", "灶", "吸管", "搅拌棒",
    "量酒器", "压汁器", "捣药", "匙", "打蛋器", "刨丝器", "擦丝器", "定时器",
    "烤网", "瓦罐", "蒸笼垫", "过滤袋", "厨房用夹", "铛",
    "蒸笼", "笼屉", "篦",
)


SYNONYM_VARIANTS = {
    ("白砂糖", "糖"), ("细砂糖", "糖"), ("绵白糖", "糖"), ("砂糖", "糖"),
    ("食用盐", "盐"), ("精盐", "盐"), ("食盐", "盐"),
    ("生抽酱油", "生抽"), ("老抽酱油", "老抽"),
    ("食用碱", "碱"), ("小苏打", "碱"),
}


QUALIFIER_PREFIXES = (
    "食用", "白", "精", "细", "粗", "大", "小", "新", "鲜", "干", "湿",
    "老", "嫩", "生", "熟", "净", "纯", "全", "特", "上",
)


FOOD_NAME_EXCEPTIONS = {
    "刀豆", "锅巴", "面包", "面包蟹", "面筋", "粉皮", "凉皮", "豆皮", "腐竹", "粉丝",
    "铁棍山药", "板栗", "火锅牛肉卷", "火锅底料", "火锅丸子", "小火锅",
}


EQUIPMENT_EXACT = {"布", "纱布", "厨房布", "纸巾", "抹布", "明火"}


def _is_equipment(name):
    if name in FOOD_NAME_EXCEPTIONS or name.startswith("火锅"):
        return False
    if name in EQUIPMENT_EXACT:
        return True
    return any(token in name for token in EQUIPMENT_TOKENS)


def parse_table_ingredients(body):
    """计算章节用 Markdown 表格列量（如戚风蛋糕）时的兜底解析。"""
    blocks = []
    current = []
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)

    ingredients = []
    issues = []
    for block in blocks:
        if len(block) < 3 or not re.fullmatch(r"\|[\s:\-|]+\|", block[1]):
            continue
        for row in block[2:]:
            cells = [strip_emphasis(cell.strip()) for cell in row.strip("|").split("|")]
            if not cells or not cells[0]:
                continue
            name = cells[0]
            if _is_equipment(name):
                continue
            amount_cell = cells[1] if len(cells) > 1 else ""
            if amount_cell:
                parsed = parse_quantity(amount_cell)
                amount, unit = parsed["amount"], parsed["unit"]
            else:
                amount, unit = None, None
            if amount is None:
                issues.append({"code": "ingredient_without_amount", "detail": f"{name} | {amount_cell}"})
            ingredients.append({
                "name": name,
                "amount": amount,
                "unit": unit,
                "amountRaw": amount_cell or None,
                "note": "",
            })
    return ingredients, issues


def _issue(code, detail, line=None):
    entry = {"code": code, "detail": detail[:120]}
    if line:
        entry["sourceLine"] = line
    return entry


def _filter_prose_blocks(body, line_offset=0):
    """把“计量说明/备注”小节整段排除，返回 (过滤后正文, 被跳过行号)。"""
    lines = body.splitlines()
    keep = []
    skipped = []
    in_prose = False
    heading_re = re.compile(rf"^(?:{'|'.join(PROSE_BLOCK_HEADINGS)})\s*[：:]\s*$")
    for index, line in enumerate(lines):
        stripped = line.strip()
        is_bullet = bool(stripped) and (
            stripped[0] in "-*+" or re.match(r"^\d+\.", stripped) is not None
        )
        if stripped and not is_bullet:
            in_prose = bool(heading_re.match(stripped))
            keep.append("")
            continue
        if in_prose and stripped:
            skipped.append((line_offset + index if line_offset else index + 1, stripped))
            keep.append("")
            continue
        keep.append(line)
    return "\n".join(keep), skipped


def parse_ingredients(body, exclude_equipment=False, line_offset=0):
    body, skipped_lines = _filter_prose_blocks(body, line_offset)
    issues = [_issue("prose_block_skipped", text, line) for line, text in skipped_lines]
    items = _bullet_items(body, line_offset)
    ingredients = []
    index = 0
    while index < len(items):
        item = items[index]
        candidates = parse_quantity_items(item["text"])
        is_group = (
            len(candidates) == 1
            and candidates[0]["reject"] is None
            and candidates[0]["amount"] is None
            and candidates[0]["amountRaw"] is None
            and index + 1 < len(items)
            and items[index + 1]["indent"] > item["indent"]
        )
        if is_group:
            group = candidates[0]["name"] or item["text"]
            index += 1
            while index < len(items) and items[index]["indent"] > item["indent"]:
                for parsed in parse_quantity_items(items[index]["text"]):
                    record = _ingredient(
                        parsed, group, issues, ingredients, items[index]["text"], items[index]["line"]
                    )
                    if record:
                        ingredients.append(record)
                index += 1
            continue

        if len(candidates) > 1:
            issues.append(_issue("compound_ingredient_line", item["text"], item["line"]))
        for parsed in candidates:
            record = _ingredient(parsed, None, issues, ingredients, item["text"], item["line"])
            if record:
                ingredients.append(record)
        index += 1
    return ingredients, issues


LIQUID_NAME_RE = re.compile(r"(?:水|油|酒|汁|奶|醋|酱|汤|露|浆|茶|咖啡|蜂蜜|糖浆|雪碧|可乐)$")
DISCRETE_UNITS = {"个", "只", "根", "片", "段", "瓣", "颗", "粒", "枚", "条", "张", "块", "把", "朵", "叶", "圈", "棵", "头", "珠", "节"}

ISSUE_FLAGS = {"amount_vague", "abnormal_unit", "amount_unit_missing"}
FLAG_CODES = {"formula_amount": "ingredient_formula_amount"}
REJECT_CODES = {
    "identity_lost": "ingredient_identity_lost",
    "unparsed": "ingredient_line_unparsed",
    "unit_conversion": "skipped_unit_conversion",
}


def _ingredient(parsed, group, issues, existing, raw_line="", line=None):
    if parsed["reject"]:
        issues.append(_issue(REJECT_CODES[parsed["reject"]], raw_line or parsed["name"], line))
        if parsed["reject"] == "identity_lost" and existing and raw_line:
            previous = existing[-1]
            previous["note"] = "；".join(
                part for part in (previous.get("note"), raw_line.strip()) if part
            )
        return None

    name = parsed["name"]
    if _is_equipment(name):
        issues.append(_issue("equipment_removed", name, line))
        return None
    if name in GROUP_HEADINGS and name not in CATEGORY_NAMES:
        return None
    if parsed["amount"] is None and PROCESS_NOTE_RE.search(parsed.get("note") or ""):
        issues.append(_issue("process_note_skipped", f"{name} | {parsed.get('note') or ''}", line))
        return None
    if parsed["unit"] in DISCRETE_UNITS and LIQUID_NAME_RE.search(name):
        issues.append(_issue("unit_name_mismatch", f"{name} | {parsed['amountRaw'] or ''}", line))
        return None
    reported = False
    for flag in parsed["flags"]:
        if flag in ISSUE_FLAGS:
            issues.append(_issue(flag, f"{name} | {parsed['amountRaw'] or ''}", line))
            reported = True
        elif flag in FLAG_CODES:
            issues.append(_issue(FLAG_CODES[flag], f"{name} | {parsed['note']}", line))
            reported = True
    if parsed["amount"] is None and not reported:
        issues.append(_issue("ingredient_without_amount", f"{name} | {parsed['amountRaw'] or ''}", line))

    record = {
        "name": name,
        "amount": parsed["amount"],
        "unit": parsed["unit"],
        "amountRaw": parsed["amountRaw"],
        "note": parsed["note"],
    }
    if group:
        record["group"] = group
    if parsed["scaledByServings"]:
        record["scaledByServings"] = True
    if "per_serving" in parsed["flags"]:
        record["perServing"] = True
    if name in CATEGORY_NAMES:
        record["categoryName"] = True
    if "amount_from_note" in parsed["flags"]:
        record["amountFromNote"] = True
    if "formula_amount" in parsed["flags"]:
        record["formulaAmount"] = True
    if "ratio_amount" in parsed["flags"]:
        record["ratioAmount"] = True
    if parsed.get("fromEnumeration"):
        record["fromEnumeration"] = True
    if parsed.get("salvaged"):
        record["salvagedFromProse"] = True
    return record


def _parse_step_records(body, line_offset=0):
    steps = []
    issues = []
    section = None
    current = None
    for index, line in enumerate(body.splitlines()):
        source_line = line_offset + index if line_offset else index + 1
        heading = re.match(r"^#{3,}\s+(.+?)\s*$", line)
        if heading:
            section = heading.group(1).strip()
            current = None
            continue
        numbered = re.match(r"^(\s*)(\d+)[.)]\s*(.*)$", line)
        if numbered:
            current = {
                "text": numbered.group(3).strip(),
                "subs": [],
                "section": section,
                "number": int(numbered.group(2)),
                "sourceLine": source_line,
            }
            steps.append(current)
            continue
        bullet = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        if bullet:
            if current is None:
                issues.append({"code": "bullet_without_step", "detail": line.strip(), "sourceLine": source_line})
            else:
                current["subs"].append(bullet.group(2).strip())
            continue
        prose = line.strip()
        if not prose:
            continue
        if current is None:
            issues.append({"code": "prose_without_step", "detail": prose, "sourceLine": source_line})
        else:
            current["subs"].append(prose)

    rendered = []
    for step in steps:
        pieces = [step["text"]] + step["subs"]
        text = " ".join(p.strip() for p in pieces if p.strip())
        text = strip_emphasis(re.sub(r"\s+", " ", text)).strip()
        if not text:
            issues.append({
                "code": "empty_step",
                "detail": f"step {step['number']}",
                "sourceLine": step["sourceLine"],
            })
            continue
        rendered.append({**step, "text": text, "subs": []})
    if not rendered:
        issues.append({"code": "empty_steps", "detail": "操作章节没有可用步骤"})
    return rendered, issues, [s["section"] for s in steps if s["section"]]


def parse_steps(body):
    rendered, issues, sections = _parse_step_records(body)
    return [step["text"] for step in rendered], issues, sections


def _is_prep_step(step):
    text = step["text"]
    if COOK_ACTION_RE.search(text):
        return False
    if PREP_ACTION_RE.search(text):
        return True
    return bool(
        step.get("section")
        and PREP_SECTION_RE.search(step["section"])
        and PREP_SECTION_ACTION_RE.search(text)
    )


def _heat_level(text):
    matches = list(dict.fromkeys(match.group(0) for match in HEAT_RE.finditer(text)))
    if len(matches) == 1:
        return matches[0], False
    return None, len(matches) > 1


def _step_duration(text):
    matches = list(STEP_DURATION_RE.finditer(text))
    if not matches:
        return None, None, False
    raw = "；".join(match.group(0).strip() for match in matches)
    ambiguous = (
        len(matches) != 1
        or matches[0].group("val2") is not None
        or bool(DURATION_CONDITION_RE.search(text))
    )
    if ambiguous:
        return None, raw, True
    match = matches[0]
    value = _to_number(match.group("val"))
    if value is None:
        return None, raw, True
    if match.group("unit") in ("小时", "钟头"):
        value *= 60
    elif match.group("unit") in ("秒", "秒钟"):
        value /= 60
    return _tidy(value), raw, False


def _cook_step(step):
    heat, heat_ambiguous = _heat_level(step["text"])
    duration, duration_raw, duration_ambiguous = _step_duration(step["text"])
    result = {"text": step["text"], "heatLevel": heat, "durationMin": duration}
    if duration_raw:
        result["durationRaw"] = duration_raw
    issues = []
    if heat_ambiguous:
        issues.append(_issue("heat_level_ambiguous", step["text"], step["sourceLine"]))
    if duration_ambiguous:
        issues.append(_issue("duration_ambiguous", step["text"], step["sourceLine"]))
    return result, issues


def _cookware_hint(*bodies):
    text = "\n".join(body for body in bodies if body)
    matches = [match.group(0) for match in COOKWARE_RE.finditer(text)]
    unique = list(dict.fromkeys(matches))
    return " / ".join(unique) if unique else None


def _pitfall_tips(additional_body, step_records):
    candidates = []
    for line in additional_body.splitlines():
        text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", line).strip()
        if text:
            candidates.append(text)
    candidates.extend(step["text"] for step in step_records)
    tips = []
    for candidate in candidates:
        text = strip_emphasis(re.sub(r"\s+", " ", candidate)).strip()
        if TIP_RE.search(text) and not TIP_SKIP_RE.search(text) and text not in tips:
            tips.append(text)
    return tips


# ---------------------------------------------------------------- 字段推断

def parse_duration(text):
    """返回 (分钟, 原文)。优先取带“全程/预计/耗时”等总时长线索的匹配。"""
    matches = list(DURATION_RE.finditer(text))
    if not matches:
        return None, None

    def minutes(match):
        value = _to_number(match.group("val"))
        second = _to_number(match.group("val2")) if match.group("val2") else None
        if value is None:
            return None
        if second is not None:
            value = max(value, second)
        return value * 60 if match.group("unit") in ("小时", "钟头") else value

    hinted = [
        m for m in matches
        if any(h in text[max(0, m.start() - 16): m.start()] for h in TOTAL_TIME_HINTS)
    ]
    pool = hinted or matches
    scored = [(value, m.group(0).strip()) for m in pool for value in [minutes(m)] if value is not None]
    if not scored:
        return None, None
    best = max(scored, key=lambda item: item[0])
    return _tidy(best[0]), best[1]


def parse_servings(text):
    match = SERVINGS_RE.search(text)
    if not match:
        return None, None
    base = int(match.group(1))
    raw = match.group(0).strip()
    return base, raw


# ---------------------------------------------------------------- 主流程

def parse_recipe(text, rel_path, commit="58c1b9a"):
    issues = []
    cleaned, counters = strip_markup(text)
    cleaned = COMMENT_RE.sub("", cleaned)

    for code, count in counters.items():
        for _ in range(count):
            issues.append({"code": code, "detail": rel_path})

    title, preamble, sections, starts = split_sections(cleaned)
    path = Path(rel_path)
    stem = path.stem

    if title:
        name = re.sub(r"的做法$", "", title).strip()
    else:
        name = stem
        issues.append({"code": "missing_title", "detail": rel_path})

    source_category = path.parts[1] if len(path.parts) > 1 else ""
    category = CATEGORY_MAP.get(source_category)
    if category is None:
        issues.append({"code": "unknown_category", "detail": source_category})

    preamble_text = "\n".join(preamble).strip()
    intro_lines = [
        line for line in preamble
        if line.strip() and not STAR_RE.search(line) and not CALORIE_RE.search(line)
    ]
    intro = strip_emphasis(re.sub(r"\s+", " ", " ".join(intro_lines))).strip()

    stars_match = STAR_RE.search(preamble_text)
    stars = len(stars_match.group(1)) if stars_match else None
    if stars is None:
        issues.append({"code": "difficulty_missing", "detail": rel_path})
        difficulty = None
    elif stars > 5:
        issues.append({"code": "difficulty_out_of_range", "detail": str(stars)})
        difficulty = None
    else:
        difficulty = DIFFICULTY_MAP[stars]

    calorie_match = CALORIE_RE.search(preamble_text)
    calories = int(calorie_match.group(1)) if calorie_match else None

    cook_minutes, cook_raw = parse_duration(preamble_text)
    if cook_minutes is None:
        issues.append({"code": "cooktime_missing", "detail": rel_path})

    calc_body = sections.get("计算", "")
    servings, servings_raw = parse_servings(calc_body) or parse_servings(cleaned)
    if servings is None:
        issues.append({"code": "servings_missing", "detail": rel_path})
    elif servings_raw and re.search(r"[-–—~〜至]", servings_raw):
        issues.append({"code": "servings_range_ambiguous", "detail": servings_raw})

    required_body = sections.get("必备原料和工具", "")
    required_line = starts.get("必备原料和工具", 0)
    calc_line = starts.get("计算", 0)

    ingredients, ingredient_issues = parse_ingredients(calc_body, line_offset=calc_line)
    ingredient_source = "计算"
    if not ingredients:
        table_ingredients, table_issues = parse_table_ingredients(calc_body)
        if table_ingredients:
            ingredients, ingredient_issues = table_ingredients, table_issues
            ingredient_source = "计算(表格)"
        else:
            fallback, fallback_issues = parse_ingredients(
                required_body, exclude_equipment=True, line_offset=required_line
            )
            if fallback:
                ingredients, ingredient_issues = fallback, fallback_issues
                ingredient_source = "必备原料和工具"
                issues.append({"code": "ingredients_from_equipment_section", "detail": rel_path})

    if ingredient_source.startswith("计算"):
        listed, listed_issues = parse_ingredients(
            required_body, exclude_equipment=True, line_offset=required_line
        )
        known = {norm_name(item["name"]) for item in ingredients}
        added = 0
        for item in listed:
            key = norm_name(item["name"])
            if not key or key in known:
                continue
            if _is_equipment(item["name"]) or re.search(r"[、，,或]|等$|类$|[—–]|\bor\b", item["name"]):
                continue
            if any(
                (
                    len(existing) >= 2
                    and (existing in key or (key.endswith(existing) and len(key) - len(existing) <= 3))
                )
                or (key, existing) in SYNONYM_VARIANTS or (existing, key) in SYNONYM_VARIANTS
                or (existing.endswith(key) and 0 < len(existing) - len(key) <= 2)
                for existing in known
            ):
                continue
            item["fromIngredientsList"] = True
            ingredients.append(item)
            known.add(key)
            added += 1
            issues.append({
                "code": "main_ingredient_recovered",
                "detail": f"{item['name']}（必备原料清单补齐，用量待核）",
            })
        for issue in listed_issues:
            if issue["code"] in ("equipment_removed", "ingredient_line_unparsed",
                                 "unit_name_mismatch", "ingredient_identity_lost",
                                 "process_note_skipped"):
                issues.append(issue)
        if added:
            ingredient_source = "计算+必备原料"
            issues.append({
                "code": "ingredients_merged_from_list",
                "detail": f"{rel_path} :: +{added} 条名称（计算节量不足）",
            })

    for issue in ingredient_issues:
        issues.append(issue)
    if not ingredients:
        issues.append({"code": "no_ingredients", "detail": rel_path})

    step_records, step_issues, step_sections = _parse_step_records(
        sections.get("操作", ""), line_offset=starts.get("操作", 0)
    )
    for issue in step_issues:
        issues.append({**issue, "detail": f"{rel_path} :: {issue['detail']}"})

    prep_records = [step for step in step_records if _is_prep_step(step)]
    cook_records = [step for step in step_records if not _is_prep_step(step)]
    prep_steps = [step["text"] for step in prep_records]
    cook_steps = []
    for step in cook_records:
        cook_step, cook_issues = _cook_step(step)
        cook_steps.append(cook_step)
        issues.extend(cook_issues)

    digest = hashlib.sha1(rel_path.replace("\\", "/").encode("utf-8")).hexdigest()[:12]
    recipe_id = f"htc_{digest}"
    record = {
        "id": recipe_id,
        "recipeId": recipe_id,
        "eatMode": "home_cook",
        "source": SOURCE_NAME,
        "sourceCommit": commit,
        "sourcePath": rel_path.replace("\\", "/"),
        "name": name,
        "nameNorm": norm_name(name),
        "category": category,
        "sourceCategory": source_category,
        "cookTimeMin": cook_minutes,
        "cookTimeRaw": cook_raw,
        "difficulty": difficulty,
        "difficultyStars": stars,
        "servingsBase": servings,
        "servingsRaw": servings_raw,
        "caloriesKcal": calories,
        "summary": intro,
        "tags": [],
        "ingredients": ingredients,
        "ingredientSource": ingredient_source,
        "steps": [step["text"] for step in step_records],
        "prepSteps": prep_steps,
        "cookSteps": cook_steps,
        "cookwareHint": _cookware_hint(required_body, sections.get("操作", "")),
        "pitfallTips": _pitfall_tips(sections.get("附加内容", ""), step_records),
        "images": [],
        "isTemplate": source_category == "template",
        "derivedFields": [
            "difficulty", "cookTimeMin", "category", "recipeId", "eatMode",
            "prepSteps", "cookSteps", "cookwareHint", "pitfallTips",
        ],
        "pendingFields": ["normName", "aisle", "tags"],
    }
    if step_sections:
        record["stepSections"] = step_sections
    return record, issues


def _write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")


def _coverage_entry(count, total):
    percent = round(count * 100 / total, 2) if total else 0
    return {
        "count": count,
        "total": total,
        "percent": percent,
        "targetPercent": 85,
        "meetsTarget": percent >= 85,
    }


def _teaching_coverage(records):
    usable = [record for record in records if not record["isTemplate"]]
    recipe_checks = {
        "recipeId": lambda record: bool(record["recipeId"]),
        "eatMode": lambda record: record["eatMode"] == "home_cook",
        "prepSteps": lambda record: bool(record["prepSteps"]),
        "cookSteps": lambda record: bool(record["cookSteps"]),
        "heatLevel": lambda record: any(step["heatLevel"] for step in record["cookSteps"]),
        "durationMin": lambda record: any(step["durationMin"] is not None for step in record["cookSteps"]),
        "cookwareHint": lambda record: bool(record["cookwareHint"]),
        "pitfallTips": lambda record: bool(record["pitfallTips"]),
    }
    recipe_level = {
        field: _coverage_entry(sum(1 for record in usable if check(record)), len(usable))
        for field, check in recipe_checks.items()
    }
    cook_steps = [step for record in usable for step in record["cookSteps"]]
    return {
        "targetPercent": 85,
        "recipeTotal": len(usable),
        "recipeLevel": recipe_level,
        "stepLevel": {
            "cookStepsTotal": len(cook_steps),
            "heatLevel": _coverage_entry(
                sum(1 for step in cook_steps if step["heatLevel"]), len(cook_steps)
            ),
            "durationMin": _coverage_entry(
                sum(1 for step in cook_steps if step["durationMin"] is not None), len(cook_steps)
            ),
        },
    }


def _detail_sample_records(records):
    by_path = {record["sourcePath"]: record for record in records if not record["isTemplate"]}
    return [by_path[path] for path in DETAIL_SAMPLE_PATHS if path in by_path]


def _render_detail_samples(records):
    samples = _detail_sample_records(records)
    lines = [
        "# 核心菜谱详情人工验收样本",
        "",
        "> 本文件由 ETL 按固定源路径生成。字段来自原文确定性抽取；空值表示未可靠抽取或不适用。",
        "> 人工核对菜名、配料、备菜顺序、火候、时长、锅具与提示后，才可验收 Gate 1-dev。",
        "",
        f"样本数：{len(samples)}。",
        "",
    ]
    for index, record in enumerate(samples, 1):
        lines.extend([
            f"## {index}. {record['name']}",
            "",
            f"- recipeId：`{record['recipeId']}`",
            f"- 源路径：`{record['sourcePath']}`",
            f"- eatMode：`{record['eatMode']}`；分类：{record['category'] or '未分类'}",
            f"- 锅具：{record['cookwareHint'] or '未可靠抽取或不适用'}",
            "",
            "### 配料",
            "",
        ])
        for item in record["ingredients"]:
            amount = item["amountRaw"] or "用量待核"
            lines.append(f"- {item['name']}：{amount}")
        lines.extend(["", "### 备菜 / 腌制", ""])
        lines.extend(f"- {text}" for text in record["prepSteps"])
        if not record["prepSteps"]:
            lines.append("- 未可靠抽取或不适用")
        lines.extend(["", "### 烹饪步骤", ""])
        for step_index, step in enumerate(record["cookSteps"], 1):
            heat = step["heatLevel"] or "火候未可靠抽取"
            duration = (
                f"{step['durationMin']} 分钟"
                if step["durationMin"] is not None
                else "时长未可靠抽取"
            )
            raw = f"；时长原文：{step['durationRaw']}" if step.get("durationRaw") else ""
            lines.append(f"{step_index}. {step['text']}（{heat}；{duration}{raw}）")
        if not record["cookSteps"]:
            lines.append("- 无可用烹饪步骤")
        lines.extend(["", "### 防翻车提示", ""])
        lines.extend(f"- {text}" for text in record["pitfallTips"])
        if not record["pitfallTips"]:
            lines.append("- 未可靠抽取或不适用")
        lines.extend([
            "",
            "### 人工验收",
            "",
            "- [ ] 菜名、配料与原文一致，缺量没有被猜测补齐",
            "- [ ] 备菜与烹饪拆分顺序正确，没有丢步骤或错配",
            "- [ ] 火候、时长、锅具与提示均有原文依据",
            "",
        ])
    return "\n".join(lines)


def build_dataset(source_root, out_dir, commit="58c1b9a"):
    source_root = Path(source_root)
    out_dir = Path(out_dir)
    files = sorted(source_root.glob("dishes/**/*.md"), key=lambda p: p.relative_to(source_root).as_posix())

    records = []
    file_map = []
    anomalies = []
    failed = []

    for path in files:
        rel_path = path.relative_to(source_root).as_posix()
        try:
            record, issues = parse_recipe(path.read_text(encoding="utf-8"), rel_path, commit)
        except Exception as exc:  # 单个文件失败不拖垮整批
            failed.append({"path": rel_path, "error": f"{type(exc).__name__}: {exc}"})
            file_map.append({"inputPath": rel_path, "outputId": None, "name": None, "status": "failed"})
            continue
        records.append(record)
        file_map.append({
            "inputPath": rel_path,
            "outputId": record["id"],
            "name": record["name"],
            "status": "ok",
        })
        for issue in issues:
            entry = {"code": issue["code"], "path": rel_path, "detail": issue["detail"]}
            if issue.get("sourceLine"):
                entry["sourceLine"] = issue["sourceLine"]
            anomalies.append(entry)

    anomalies.sort(key=lambda item: (item["code"], item["path"], item.get("sourceLine") or 0, item["detail"]))
    file_map.sort(key=lambda item: item["inputPath"])
    records.sort(key=lambda item: item["sourcePath"])

    counts = {}
    for item in anomalies:
        counts[item["code"]] = counts.get(item["code"], 0) + 1

    duplicate_groups = []
    by_norm = {}
    for record in records:
        by_norm.setdefault(record["nameNorm"], []).append(record)
    for key, group in sorted(by_norm.items()):
        if len(group) > 1:
            duplicate_groups.append({
                "name": group[0]["name"],
                "nameNorm": key,
                "paths": sorted(r["sourcePath"] for r in group),
            })

    by_category = {}
    for record in records:
        label = record["category"] or "未分类"
        by_category[label] = by_category.get(label, 0) + 1

    empty_step_recipes = sorted({
        item["path"] for item in anomalies if item["code"] == "empty_step"
    })
    all_ingredients = [item for record in records for item in record["ingredients"]]
    from_list = sum(1 for item in all_ingredients if item.get("fromIngredientsList"))
    enumerated = sum(1 for item in all_ingredients if item.get("fromEnumeration"))
    ratio_items = sum(1 for item in all_ingredients if item.get("ratioAmount"))
    salvaged = sum(1 for item in all_ingredients if item.get("salvagedFromProse"))
    per_serving = sum(1 for item in all_ingredients if item.get("perServing"))
    name_only = sum(
        1 for item in all_ingredients
        if item["amount"] is None
        and (item.get("fromIngredientsList") or item.get("fromEnumeration") or item.get("ratioAmount"))
    )
    usable = [r for r in records if not r["isTemplate"]]
    ingredient_total = sum(len(r["ingredients"]) for r in records)
    step_total = sum(len(r["steps"]) for r in records)

    report = {
        "source": {
            "name": SOURCE_NAME,
            "license": SOURCE_LICENSE,
            "commit": commit,
            "inputGlob": "dishes/**/*.md",
        },
        "totals": {
            "inputFiles": len(files),
            "parsed": len(records),
            "failed": len(failed),
            "usable": len(usable),
            "template": len(records) - len(usable),
        },
        "coverage": {
            "ingredients": ingredient_total,
            "steps": step_total,
            "recipesWithSteps": sum(1 for r in records if r["steps"]),
            "recipesWithIngredients": sum(1 for r in records if r["ingredients"]),
        },
        "quality": {
            "emptyStepIssues": counts.get("empty_step", 0),
            "emptyStepRecipes": len(empty_step_recipes),
            "recipesWithoutSteps": counts.get("empty_steps", 0),
            "duplicateNameGroups": len(duplicate_groups),
            "duplicateNames": duplicate_groups,
            "externalImagesRemoved": counts.get("image_removed", 0),
            "externalLinksRemoved": counts.get("external_link_removed", 0),
            "missingCookTime": counts.get("cooktime_missing", 0),
            "missingServings": counts.get("servings_missing", 0),
            "missingDifficulty": counts.get("difficulty_missing", 0),
            "ingredientsWithoutAmount": sum(1 for item in all_ingredients if item["amount"] is None),
            "abnormalUnits": counts.get("abnormal_unit", 0),
            "amountUnitMissing": counts.get("amount_unit_missing", 0),
            "amountVague": counts.get("amount_vague", 0),
            "compoundIngredientLines": counts.get("compound_ingredient_line", 0),
            "unknownCategories": counts.get("unknown_category", 0),
            "unparsedLines": counts.get("ingredient_line_unparsed", 0),
            "unparsedRecipes": len({item["path"] for item in anomalies if item["code"] == "ingredient_line_unparsed"}),
            "identityLostLines": counts.get("ingredient_identity_lost", 0),
            "formulaIngredients": counts.get("ingredient_formula_amount", 0),
            "ingredientsFromList": from_list,
            "enumerationIngredients": enumerated,
            "ratioIngredients": ratio_items,
            "salvagedIngredients": salvaged,
            "perServingIngredients": per_serving,
            "nameOnlyIngredients": name_only,
        },
        "byCategory": dict(sorted(by_category.items())),
        "teachingCoverage": _teaching_coverage(records),
        "detailSamplePaths": [record["sourcePath"] for record in _detail_sample_records(records)],
        "anomalyCounts": dict(sorted(counts.items())),
        "failedFiles": failed,
    }

    _write_json(out_dir / "howtocook_recipes.json", records)
    _write_json(out_dir / "howtocook_file_map.json", file_map)
    _write_json(out_dir / "howtocook_anomalies.json", {"counts": dict(sorted(counts.items())), "items": anomalies})
    _write_json(out_dir / "howtocook_parse_report.json", report)
    (out_dir / "howtocook_detail_samples.md").write_text(
        _render_detail_samples(records), encoding="utf-8"
    )
    return report
