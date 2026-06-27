"""從 config/models.json 載入 LLM 設定。

支援兩種格式：
1) 新格式（建議）：
   {
     "defaultProvider": "ollama",
     "providers": {
       "ollama": {"baseUrl": "...", "model": "qwen3-coder", "presets": {...}},
       "mock": {"enabled": true}
     }
   }
2) 舊格式（扁平）：{"provider": "ollama", "baseUrl": "...", "modelName": "..."}

找不到檔案或解析失敗時，退回 .env 設定。
"""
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


def _parse_ollama_provider(pcfg: dict) -> LLMConfig:
    presets = pcfg.get("presets", {}) or {}
    model = (
        pcfg.get("model")
        or pcfg.get("modelName")
        or pcfg.get("model_name")
        or "qwen3-coder"
    )
    return LLMConfig(
        provider="ollama",
        base_url=pcfg.get("baseUrl") or pcfg.get("base_url") or "http://localhost:11434",
        model_name=_resolve_preset(model, presets),
        temperature=float(pcfg.get("temperature", 0.3)),
        timeout=float(pcfg.get("timeoutSeconds", pcfg.get("timeout", 120))),
        max_retries=int(pcfg.get("maxRetries", pcfg.get("max_retries", 3))),
        options=dict(pcfg.get("options", {}) or {}),
    )


def _parse_new_format(data: dict) -> LLMConfig:
    default = str(data.get("defaultProvider", "mock")).lower()
    providers = data.get("providers", {}) or {}
    pcfg = providers.get(default, {}) or {}
    if default == "ollama":
        return _parse_ollama_provider(pcfg)
    # mock 或其他：只需要 provider 名稱
    return LLMConfig(provider=default)


def _parse_flat_format(data: dict) -> LLMConfig:
    provider = str(data.get("provider", "mock")).lower()
    if provider == "ollama":
        return _parse_ollama_provider(data)
    return LLMConfig(provider=provider)


def load_llm_config_from_file(path: Path) -> LLMConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "providers" in data or "defaultProvider" in data:
        return _parse_new_format(data)
    return _parse_flat_format(data)


@lru_cache
def get_llm_config() -> LLMConfig:
    path = settings.models_config_path
    if path.exists():
        try:
            return load_llm_config_from_file(path)
        except (json.JSONDecodeError, ValueError, OSError, KeyError):
            pass
    # 找不到或解析失敗 -> 退回 .env 設定
    return LLMConfig(
        provider=settings.llm_adapter.lower(),
        base_url=settings.ollama_base_url,
        model_name=settings.ollama_model,
    )
