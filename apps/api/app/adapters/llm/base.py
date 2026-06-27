"""LLM adapter 抽象介面。

子類別最少只需實作 `complete()`；本基底類別會用 prompt templates 加上
JSON 解析提供角色 / 世界觀 / 分鏡的預設實作。
- mock 子類別以規則覆寫這些 domain 方法。
- ollama 子類別覆寫 `_generate_json` 加入 format=json、重試與修復。
"""
from __future__ import annotations

import abc
from typing import Any

from ..base import CharacterDraft, ShotDraft, WorldDraft
from . import prompts
from .jsonio import extract_json


class LLMAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def complete(self, prompt: str, system: str = "") -> str:
        """回傳純文字補全結果。"""
        raise NotImplementedError

    # === JSON 產生（子類別可覆寫以加入重試 / 修復）===
    def _generate_json(self, system: str, prompt: str) -> Any:
        """呼叫 complete() 並解析 JSON；失敗時拋出 ValueError。"""
        return extract_json(self.complete(prompt, system))

    def _safe_generate(self, system: str, prompt: str, default: Any) -> Any:
        try:
            return self._generate_json(system, prompt)
        except Exception:  # noqa: BLE001 - 解析或連線失敗都回退預設值
            return default

    # === Domain 方法 ===
    def extract_characters(self, text: str) -> list[CharacterDraft]:
        system, prompt = prompts.characters_messages(text)
        data = self._safe_generate(system, prompt, default=[])
        return [
            CharacterDraft(
                name=d.get("name", ""),
                aliases=d.get("aliases", []) or [],
                description=d.get("description", ""),
                appearance=d.get("appearance", ""),
            )
            for d in _as_list(data)
            if isinstance(d, dict) and d.get("name")
        ]

    def extract_world(self, text: str) -> list[WorldDraft]:
        system, prompt = prompts.world_messages(text)
        data = self._safe_generate(system, prompt, default=[])
        return [
            WorldDraft(
                category=d.get("category", "setting"),
                name=d.get("name", ""),
                description=d.get("description", ""),
            )
            for d in _as_list(data)
            if isinstance(d, dict) and d.get("name")
        ]

    def generate_storyboard(self, scene_text: str) -> list[ShotDraft]:
        system, prompt = prompts.storyboard_messages(scene_text)
        data = self._safe_generate(system, prompt, default=[])
        shots = [
            ShotDraft(
                shot_description=d.get("shot_description", ""),
                image_prompt=d.get("image_prompt", ""),
                narration_text=d.get("narration_text", ""),
                duration=_as_float(d.get("duration"), 4.0),
            )
            for d in _as_list(data)
            if isinstance(d, dict)
        ]
        return shots


_ITEM_KEYS = ("name", "shot_description")


def _as_list(data: Any) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        # 物件本身就是單一項目（含 name / shot_description）
        if any(k in data for k in _ITEM_KEYS):
            return [data]
        # 否則可能是包一層，如 {"characters": [...]}
        for v in data.values():
            if isinstance(v, list):
                return v
        return [data]
    return []


def _as_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
