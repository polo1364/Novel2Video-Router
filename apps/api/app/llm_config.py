"""從 config/models.json 載入 LLM 設定（含 .env fallback）。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .config import settings


@dataclass
class LLMConfig:
    provider: str = "mock"  # mock | ollama
    base_url: str = "http://localhost:11434"
    model_name: str = "qwen3-coder"
    temperature: float = 0.3
    timeout: float = 120.0
    max_retries: int = 3
    options: dict = field(default_factory=dict)


def _resolve_preset(name: str, presets: dict) -> str:
    return presets.get(name, name)


def load_llm_config_from_file(path: Path) -> LLMConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    presets = data.get("presets", {}) or {}
    model = (
        data.get("modelName") or data.get("model_name") or "qwen3-coder"
    )
    return LLMConfig(
        provider=str(data.get("provider", "mock")).lower(),
        base_url=data.get("baseUrl") or data.get("base_url") or "http://localhost:11434",
        model_name=_resolve_preset(model, presets),
        temperature=float(data.get("temperature", 0.3)),
        timeout=float(data.get("timeoutSeconds", data.get("timeout", 120))),
        max_retries=int(data.get("maxRetries", data.get("max_retries", 3))),
        options=dict(data.get("options", {}) or {}),
    )


@lru_cache
def get_llm_config() -> LLMConfig:
    path = settings.models_config_path
    if path.exists():
        try:
            return load_llm_config_from_file(path)
        except (json.JSONDecodeError, ValueError, OSError):
            pass
    # 找不到或解析失敗 -> 退回 .env 設定
    return LLMConfig(
        provider=settings.llm_adapter.lower(),
        base_url=settings.ollama_base_url,
        model_name=settings.ollama_model,
    )
