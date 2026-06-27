"""LLM adapter 抽象介面（可切換 mock / ollama / 其他）。

公開介面：
- generate_text(prompt, system="")  -> str        純文字補全
- generate_json(prompt, schema=None, system="", task=...) -> Any   產生並解析 JSON
- health_check() -> bool                            連線 / 可用性檢查

穩定化機制：
- 設定 self.project_id 後，每次 generate_json 會把 prompt / raw / parsed 落盤到
  data/logs/{projectId}/llm/。
- domain 方法會對每筆資料做輕量 schema 驗證（缺欄補預設、記 warning），不中斷 pipeline。
- JSON 解析失敗時，若設定了 fallback adapter（通常為 MockLLMAdapter）會自動回退。
"""
from __future__ import annotations

import abc
import logging
from typing import Any

from ..base import CharacterDraft, ShotDraft, WorldDraft
from . import prompt_log, prompts, validation
from .jsonio import extract_json

logger = logging.getLogger("llm")


class LLMAdapter(abc.ABC):
    name = "base"

    # 子類別可設定一個後備 adapter（JSON 失敗時改用它）
    _fallback: "LLMAdapter | None" = None
    # 由 orchestrator 設定，用於 prompt log 與 warning 落盤
    project_id: int | None = None

    # === 核心介面 ===
    @abc.abstractmethod
    def generate_text(self, prompt: str, system: str = "") -> str:
        """回傳純文字補全結果。"""
        raise NotImplementedError

    def generate_json(
        self, prompt: str, schema: Any = None, system: str = "", task: str = "generate"
    ) -> Any:
        """產生並解析 JSON；失敗時拋出 ValueError（並落盤記錄）。"""
        raws: list[str] = []
        try:
            parsed, raws = self._raw_generate_json(prompt, schema, system)
        except Exception as exc:  # noqa: BLE001
            if not raws:
                raws = getattr(self, "_last_raws", [])
            self._log_call(task, system, prompt, raws, None, False, str(exc))
            raise
        self._log_call(task, system, prompt, raws, parsed, True, "")
        return parsed

    def _raw_generate_json(
        self, prompt: str, schema: Any, system: str
    ) -> tuple[Any, list[str]]:
        """回傳 (parsed, raw_responses)。子類別可覆寫加入重試 / 修復。"""
        raw = self.generate_text(prompt, system)
        return extract_json(raw), [raw]

    @abc.abstractmethod
    def health_check(self) -> bool:
        """檢查 adapter 是否可用（mock 永遠 True；ollama 檢查連線）。"""
        raise NotImplementedError

    # 向後相容舊呼叫點
    def complete(self, prompt: str, system: str = "") -> str:
        return self.generate_text(prompt, system)

    # === domain 方法 ===
    def extract_characters(self, text: str) -> list[CharacterDraft]:
        system, prompt = prompts.characters_messages(text)
        try:
            data = self.generate_json(prompt, system=system, task="characters")
        except Exception as exc:  # noqa: BLE001
            return self._fallback_or(
                "extract_characters", exc, lambda fb: fb.extract_characters(text), []
            )
        log = self._plog()
        out: list[CharacterDraft] = []
        for i, raw in enumerate(_as_list(data)):
            d = validation.coerce_item(raw, validation.CHARACTER_SPEC, "characters", log, i)
            if not d["name"]:
                continue
            out.append(
                CharacterDraft(
                    name=d["name"],
                    aliases=d["aliases"] or [],
                    description=d["description"],
                    appearance=d["appearance"],
                )
            )
        return out

    def extract_world(self, text: str) -> list[WorldDraft]:
        system, prompt = prompts.world_messages(text)
        try:
            data = self.generate_json(prompt, system=system, task="world")
        except Exception as exc:  # noqa: BLE001
            return self._fallback_or(
                "extract_world", exc, lambda fb: fb.extract_world(text), []
            )
        log = self._plog()
        out: list[WorldDraft] = []
        for i, raw in enumerate(_as_list(data)):
            d = validation.coerce_item(raw, validation.WORLD_SPEC, "world", log, i)
            if not d["name"]:
                continue
            out.append(
                WorldDraft(
                    category=d["category"],
                    name=d["name"],
                    description=d["description"],
                )
            )
        return out

    def generate_storyboard(self, scene_text: str) -> list[ShotDraft]:
        system, prompt = prompts.storyboard_messages(scene_text)
        try:
            data = self.generate_json(prompt, system=system, task="storyboard")
        except Exception as exc:  # noqa: BLE001
            return self._fallback_or(
                "generate_storyboard",
                exc,
                lambda fb: fb.generate_storyboard(scene_text),
                [],
            )
        log = self._plog()
        out: list[ShotDraft] = []
        for i, raw in enumerate(_as_list(data)):
            d = validation.coerce_item(raw, validation.SHOT_SPEC, "storyboard", log, i)
            out.append(
                ShotDraft(
                    shot_description=d["shot_description"],
                    image_prompt=d["image_prompt"],
                    narration_text=d["narration_text"],
                    duration=validation.coerce_duration(d["duration"]),
                )
            )
        return out

    def generate_image_prompt(self, description: str) -> str:
        system, prompt = prompts.image_prompt_messages(description)
        try:
            data = self.generate_json(prompt, system=system, task="image_prompt")
        except Exception as exc:  # noqa: BLE001
            return self._fallback_or(
                "generate_image_prompt",
                exc,
                lambda fb: fb.generate_image_prompt(description),
                "",
            )
        if isinstance(data, dict):
            return data.get("image_prompt", "") or ""
        if isinstance(data, str):
            return data
        return ""

    # === 工具 ===
    def _plog(self) -> logging.Logger:
        """取得 project logger（若有 project_id），否則用模組 logger。"""
        if self.project_id is not None:
            try:
                from ...logging_utils import get_project_logger

                return get_project_logger(self.project_id)
            except Exception:  # noqa: BLE001
                pass
        return logger

    def _log_call(
        self,
        task: str,
        system: str,
        prompt: str,
        raws: list[str],
        parsed: Any,
        ok: bool,
        error: str,
    ) -> None:
        if self.project_id is None:
            return
        prompt_log.write(
            self.project_id,
            task,
            {
                "task": task,
                "adapter": self.name,
                "ok": ok,
                "error": error,
                "system": system,
                "prompt": prompt,
                "raw_responses": raws,
                "parsed": parsed,
            },
        )

    def _fallback_or(self, method: str, exc: Exception, call, default: Any) -> Any:
        log = self._plog()
        if self._fallback is not None:
            log.warning(
                "[%s] %s 失敗（%s），回退至 %s adapter",
                self.name,
                method,
                exc,
                self._fallback.name,
            )
            try:
                self._fallback.project_id = self.project_id
                return call(self._fallback)
            except Exception as fb_exc:  # noqa: BLE001
                log.error("[%s] fallback 仍失敗：%s", self.name, fb_exc)
                return default
        log.warning("[%s] %s 失敗（%s），回傳預設值", self.name, method, exc)
        return default


_ITEM_KEYS = ("name", "shot_description", "image_prompt", "title", "summary")


def _as_list(data: Any) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if any(k in data for k in _ITEM_KEYS):
            return [data]
        for v in data.values():
            if isinstance(v, list):
                return v
        return [data]
    return []
