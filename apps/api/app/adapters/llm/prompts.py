"""LLM prompt templates。所有任務都要求模型只輸出合法 JSON。

注意：以 str.format() 套用，因此 JSON 範例中的大括號需以 {{ }} 跳脫。
"""
from __future__ import annotations

_JSON_RULES = (
    "嚴格要求：只輸出一個合法的 JSON，不要輸出任何說明文字、前言、註解或 markdown "
    "標記（不要使用 ```）。不要輸出思考過程。"
)

# === 角色抽取 ===
CHARACTERS_SYSTEM = "你是專業的小說分析助手。" + _JSON_RULES

CHARACTERS_PROMPT = (
    "從以下小說內容抽取主要角色。輸出 JSON 陣列，每個元素為物件，欄位：\n"
    '- "name"：角色名稱（字串）\n'
    '- "aliases"：別名（字串陣列，可為空陣列）\n'
    '- "description"：角色簡介（字串）\n'
    '- "appearance"：外貌特徵（字串，供生圖參考）\n\n'
    "輸出範例：\n"
    '[{{"name":"林動","aliases":["林公子"],"description":"故事主角，性格堅毅。",'
    '"appearance":"黑髮少年，身著青衫。"}}]\n\n'
    "{rules}\n\n"
    "小說內容：\n{text}"
)

# === 世界觀抽取 ===
WORLD_SYSTEM = "你是專業的小說世界觀分析助手。" + _JSON_RULES

WORLD_PROMPT = (
    "從以下小說內容抽取世界觀設定（地點、組織、種族、特殊名詞等）。"
    "輸出 JSON 陣列，每個元素為物件，欄位：\n"
    '- "category"：分類（如 place / organization / setting）\n'
    '- "name"：名稱（字串）\n'
    '- "description"：說明（字串）\n\n'
    "輸出範例：\n"
    '[{{"category":"place","name":"玄黃城","description":"修士聚集的大城。"}}]\n\n'
    "{rules}\n\n"
    "小說內容：\n{text}"
)

# === 分鏡生成 ===
STORYBOARD_SYSTEM = "你是專業的影視分鏡師。" + _JSON_RULES

STORYBOARD_PROMPT = (
    "為以下場景生成分鏡（2 到 5 個鏡頭）。輸出 JSON 陣列，每個元素為物件，欄位：\n"
    '- "shot_description"：中文鏡頭描述（字串）\n'
    '- "image_prompt"：英文生圖提示詞（字串，含畫面風格與內容）\n'
    '- "narration_text"：中文旁白（字串）\n'
    '- "duration"：鏡頭秒數（數字，2 到 8）\n\n'
    "輸出範例：\n"
    '[{{"shot_description":"夜晚城牆上獨自佇立的少年",'
    '"image_prompt":"night, castle wall, lone young man, cinematic, detailed",'
    '"narration_text":"夜色深沉，他獨自站在城牆上。","duration":4}}]\n\n'
    "{rules}\n\n"
    "場景內容：\n{text}"
)

# === JSON 修復（解析失敗時使用）===
REPAIR_SYSTEM = "你是 JSON 修復器。" + _JSON_RULES

REPAIR_PROMPT = (
    "以下文字應該是一個 JSON 陣列，但格式不正確或包含多餘內容。"
    "請只輸出修正後的合法 JSON 陣列，不要任何其他文字。\n\n"
    "原始輸出：\n{broken}"
)


def characters_messages(text: str) -> tuple[str, str]:
    return CHARACTERS_SYSTEM, CHARACTERS_PROMPT.format(rules=_JSON_RULES, text=text)


def world_messages(text: str) -> tuple[str, str]:
    return WORLD_SYSTEM, WORLD_PROMPT.format(rules=_JSON_RULES, text=text)


def storyboard_messages(text: str) -> tuple[str, str]:
    return STORYBOARD_SYSTEM, STORYBOARD_PROMPT.format(rules=_JSON_RULES, text=text)


def repair_messages(broken: str) -> tuple[str, str]:
    return REPAIR_SYSTEM, REPAIR_PROMPT.format(broken=broken[:4000])
