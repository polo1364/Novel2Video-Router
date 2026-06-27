"""LLM prompt templates。

模板本體放在 config/prompts/*.md，方便非工程人員直接編輯；
找不到檔案時退回本檔內建的預設模板。system 提示詞與 JSON 規則仍保留在程式中。

注意：模板以「token 取代」套用（只替換 {text} / {rules} / {schema}），
因此 markdown 內可直接寫正常的 JSON 大括號，不需跳脫。
"""
from __future__ import annotations

from ...config import settings

_JSON_RULES = (
    "嚴格要求：只輸出一個合法的 JSON，不要輸出任何說明文字、前言、註解或 markdown "
    "標記（不要使用 ```）。不要輸出思考過程。"
)

# === system 提示詞 ===
CHARACTERS_SYSTEM = "你是專業的小說分析助手。" + _JSON_RULES
WORLD_SYSTEM = "你是專業的小說世界觀分析助手。" + _JSON_RULES
STORYBOARD_SYSTEM = "你是專業的影視分鏡師。" + _JSON_RULES
IMAGE_PROMPT_SYSTEM = "你是專業的 AI 生圖提示詞工程師。" + _JSON_RULES
CHAPTER_SYSTEM = "你是專業的小說編輯。" + _JSON_RULES
SCENE_SYSTEM = "你是專業的小說編輯。" + _JSON_RULES
REPAIR_SYSTEM = "你是 JSON 修復器。" + _JSON_RULES

# === 找不到 md 檔時的內建後備模板 ===
_BUILTIN: dict[str, str] = {
    "character_extract": (
        "從以下小說內容抽取主要角色。輸出 JSON 陣列，每個元素為物件，欄位："
        '"name"、"aliases"、"description"、"appearance"。\n\n{rules}\n\n小說內容：\n{text}'
    ),
    "world_extract": (
        "從以下小說內容抽取世界觀設定。輸出 JSON 陣列，每個元素為物件，欄位："
        '"category"、"name"、"description"。\n\n{rules}\n\n小說內容：\n{text}'
    ),
    "storyboard": (
        "把場景拆成 2-5 個鏡頭。輸出一個 JSON 物件，含欄位 \"shots\"（陣列），"
        '每個鏡頭含 "shot_description"、"image_prompt"、"narration_text"、"duration"。'
        "\n\n{rules}\n\n場景內容：\n{text}"
    ),
    "image_prompt": (
        "把鏡頭描述轉成英文生圖提示詞。輸出 JSON 物件，含欄位 \"image_prompt\"。"
        "\n\n{rules}\n\n鏡頭描述：\n{text}"
    ),
    "chapter_split": (
        "把小說全文切分為章節。輸出 JSON 陣列，每個元素含 \"title\"、\"content\"。"
        "\n\n{rules}\n\n小說全文：\n{text}"
    ),
    "scene_split": (
        "把章節切分為場景。輸出 JSON 陣列，每個元素含 \"summary\"、\"content\"。"
        "\n\n{rules}\n\n章節內容：\n{text}"
    ),
}

REPAIR_PROMPT = (
    "以下文字應該是一個合法 JSON，但格式不正確或包含多餘內容。"
    "請只輸出修正後的合法 JSON，不要任何其他文字。\n\n原始輸出：\n{broken}"
)


def _load_template(name: str) -> str:
    path = settings.prompts_path / f"{name}.md"
    if path.exists():
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            pass
    return _BUILTIN[name]


def _render(template: str, **tokens: str) -> str:
    out = template
    for key, value in tokens.items():
        out = out.replace("{" + key + "}", value)
    return out


def characters_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("character_extract"), rules=_JSON_RULES, text=text)
    return CHARACTERS_SYSTEM, body


def world_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("world_extract"), rules=_JSON_RULES, text=text)
    return WORLD_SYSTEM, body


def storyboard_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("storyboard"), rules=_JSON_RULES, text=text)
    return STORYBOARD_SYSTEM, body


def image_prompt_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("image_prompt"), rules=_JSON_RULES, text=text)
    return IMAGE_PROMPT_SYSTEM, body


def chapter_split_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("chapter_split"), rules=_JSON_RULES, text=text)
    return CHAPTER_SYSTEM, body


def scene_split_messages(text: str) -> tuple[str, str]:
    body = _render(_load_template("scene_split"), rules=_JSON_RULES, text=text)
    return SCENE_SYSTEM, body


def repair_messages(broken: str) -> tuple[str, str]:
    return REPAIR_SYSTEM, _render(REPAIR_PROMPT, broken=broken[:4000])
