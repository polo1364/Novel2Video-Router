"""Ollama LLM adapter：接本地 Ollama（Qwen / DeepSeek 等）。

特性：
- 使用 /api/generate 並開啟 format=json，強制模型輸出 JSON。
- 解析失敗時自動重試，並送出「修復」prompt 請模型修正為合法 JSON。
- 相容推理型模型（如 deepseek-r1）會在 jsonio 移除 <think> 區塊。
"""
from __future__ import annotations

from typing import Any

import httpx

from ...llm_config import LLMConfig
from . import prompts
from .base import LLMAdapter
from .jsonio import clean_text, extract_json


class OllamaLLMAdapter(LLMAdapter):
    name = "ollama"

    def __init__(self, config: LLMConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self.model = config.model_name

    def complete(
        self, prompt: str, system: str = "", force_json: bool = True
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

    def _generate_json(self, system: str, prompt: str) -> Any:
        """重試 + 修復：成功則回傳解析結果，全部失敗則拋出 ValueError。"""
        attempts = max(1, self.config.max_retries)
        cur_system, cur_prompt = system, prompt
        last_raw = ""

        for _ in range(attempts):
            last_raw = self.complete(cur_prompt, cur_system, force_json=True)
            try:
                return extract_json(last_raw)
            except ValueError:
                # 下一輪改用修復 prompt，把上次輸出餵回去請模型修正
                cur_system, cur_prompt = prompts.repair_messages(
                    clean_text(last_raw)
                )

        # 最後再嘗試解析一次（會在失敗時拋出 ValueError，由上層回退預設值）
        return extract_json(last_raw)

    def health(self) -> bool:
        """檢查 Ollama 是否可連線。"""
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False
