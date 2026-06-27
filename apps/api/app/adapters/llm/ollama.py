"""Ollama LLM adapter（stub）。

預留接 Qwen / DeepSeek 等本地模型。MVP 尚未啟用，僅提供 complete() 骨架。
真實串接：POST {base_url}/api/generate 或 /api/chat。
domain 方法（角色 / 世界觀 / 分鏡）沿用基底類別以 JSON prompt 解析的預設實作。
"""
from __future__ import annotations

import httpx

from .base import LLMAdapter


class OllamaLLMAdapter(LLMAdapter):
    name = "ollama"

    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def complete(self, prompt: str, system: str = "") -> str:
        # TODO(stage2): 加入重試、串流、timeout、JSON mode。
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system,
            "stream": False,
        }
        resp = httpx.post(
            f"{self.base_url}/api/generate", json=payload, timeout=120
        )
        resp.raise_for_status()
        return resp.json().get("response", "")
