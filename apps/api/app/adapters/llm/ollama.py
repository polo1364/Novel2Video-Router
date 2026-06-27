"""Ollama LLM adapter：接本地 Ollama（Qwen / DeepSeek 等）。

特性：
- generate_text 使用 /api/generate；generate_json 開啟 format=json 強制輸出 JSON。
- JSON 解析失敗時自動重試，並送出「修復」prompt 請模型修正為合法 JSON。
- 相容推理型模型（如 deepseek-r1），jsonio 會移除 <think> 區塊。
- 全部重試 / 修復仍失敗時，domain 方法會回退到 MockLLMAdapter（見 base）。
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from ...llm_config import LLMConfig
from . import prompts
from .base import LLMAdapter
from .jsonio import clean_text, extract_json
from .mock import MockLLMAdapter

logger = logging.getLogger("llm")


class OllamaLLMAdapter(LLMAdapter):
    name = "ollama"

    def __init__(self, config: LLMConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self.model = config.model_name
        # JSON 全部失敗時回退到 mock，讓 pipeline 不中斷
        self._fallback = MockLLMAdapter()

    def generate_text(
        self, prompt: str, system: str = "", force_json: bool = False
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                **self.config.options,
            },
        }
        if force_json:
            payload["format"] = "json"

        resp = httpx.post(
            f"{self.base_url}/api/generate",
            json=payload,
            timeout=self.config.timeout,
        )
        resp.raise_for_status()
        return resp.json().get("response", "")

    def _raw_generate_json(
        self, prompt: str, schema: Any, system: str
    ) -> tuple[Any, list[str]]:
        """重試 + 修復：回傳 (parsed, raw_responses)；全部失敗拋 ValueError。"""
        attempts = max(1, self.config.max_retries)
        cur_system, cur_prompt = system, prompt
        raws: list[str] = []
        last_raw = ""

        for i in range(attempts):
            last_raw = self.generate_text(cur_prompt, cur_system, force_json=True)
            raws.append(last_raw)
            try:
                return extract_json(last_raw), raws
            except ValueError:
                logger.warning(
                    "[ollama] JSON 解析失敗（第 %s/%s 次），嘗試修復",
                    i + 1,
                    attempts,
                )
                cur_system, cur_prompt = prompts.repair_messages(
                    clean_text(last_raw)
                )

        # 供 base 在 except 時取得原始輸出落盤
        self._last_raws = raws
        # 最後再解析一次；失敗會拋 ValueError，由 base 的 domain 方法回退 mock
        return extract_json(last_raw), raws

    def health_check(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def list_models(self) -> list[str]:
        """回傳 Ollama 已安裝的模型名稱（健檢 / 測試用）。"""
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            return [m.get("name", "") for m in resp.json().get("models", [])]
        except httpx.HTTPError:
            return []
