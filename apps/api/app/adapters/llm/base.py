"""LLM adapter 抽象介面。

子類別最少只需實作 `complete()`；本基底類別會用 `complete()` 加上
prompt 工程提供角色 / 世界觀 / 分鏡的預設實作（解析 JSON）。
mock 子類別會直接以規則覆寫這些 domain 方法。
"""
from __future__ import annotations

import abc
import json

from ..base import CharacterDraft, ShotDraft, WorldDraft


class LLMAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def complete(self, prompt: str, system: str = "") -> str:
        """回傳純文字補全結果。"""
        raise NotImplementedError

    # === Domain 方法（預設以 complete() + JSON 解析實作）===
    def extract_characters(self, text: str) -> list[CharacterDraft]:
        raw = self.complete(
            prompt=(
                "從以下小說內容抽取主要角色，輸出 JSON 陣列，每個元素含 "
                '"name"、"aliases"(陣列)、"description"、"appearance"。'
                f"\n\n內容：\n{text}"
            ),
            system="你是小說分析助手，只輸出 JSON。",
        )
        data = _safe_json(raw, default=[])
        return [
            CharacterDraft(
                name=d.get("name", ""),
                aliases=d.get("aliases", []) or [],
                description=d.get("description", ""),
                appearance=d.get("appearance", ""),
            )
            for d in data
            if d.get("name")
        ]

    def extract_world(self, text: str) -> list[WorldDraft]:
        raw = self.complete(
            prompt=(
                "從以下小說內容抽取世界觀設定（地點、組織、名詞等），輸出 JSON 陣列，"
                '每個元素含 "category"、"name"、"description"。'
                f"\n\n內容：\n{text}"
            ),
            system="你是小說世界觀分析助手，只輸出 JSON。",
        )
        data = _safe_json(raw, default=[])
        return [
            WorldDraft(
                category=d.get("category", "setting"),
                name=d.get("name", ""),
                description=d.get("description", ""),
            )
            for d in data
            if d.get("name")
        ]

    def generate_storyboard(self, scene_text: str) -> list[ShotDraft]:
        raw = self.complete(
            prompt=(
                "為以下場景生成分鏡，輸出 JSON 陣列，每個元素含 "
                '"shot_description"(中文鏡頭描述)、"image_prompt"(英文生圖提示詞)、'
                '"narration_text"(中文旁白)、"duration"(秒,數字)。'
                f"\n\n場景：\n{scene_text}"
            ),
            system="你是分鏡師，只輸出 JSON。",
        )
        data = _safe_json(raw, default=[])
        return [
            ShotDraft(
                shot_description=d.get("shot_description", ""),
                image_prompt=d.get("image_prompt", ""),
                narration_text=d.get("narration_text", ""),
                duration=float(d.get("duration", 4.0) or 4.0),
            )
            for d in data
        ]


def _safe_json(raw: str, default):
    try:
        start = raw.find("[")
        end = raw.rfind("]")
        if start != -1 and end != -1:
            return json.loads(raw[start : end + 1])
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return default
