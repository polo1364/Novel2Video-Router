"""從 config/tools.json 載入外部工具設定（ComfyUI 等）。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .config import settings


@dataclass
class ComfyUIConfig:
    base_url: str = "http://localhost:8188"
    checkpoint: str = "v1-5-pruned-emaonly.safetensors"
    steps: int = 20
    cfg: float = 7.0
    sampler_name: str = "euler"
    scheduler: str = "normal"
    negative_prompt: str = (
        "lowres, bad anatomy, bad hands, watermark, text, blurry"
    )
    timeout: float = 300.0
    poll_interval: float = 1.0
    workflow_path: str | None = None


@dataclass
class ImageToolsConfig:
    provider: str = "mock"  # mock | comfyui
    comfyui: ComfyUIConfig = field(default_factory=ComfyUIConfig)


@dataclass
class GptSoVitsConfig:
    base_url: str = "http://localhost:9880"
    reference_audio: str = ""
    prompt_text: str = ""
    language: str = "zh"


@dataclass
class CosyVoiceConfig:
    base_url: str = "http://localhost:50000"
    language: str = "zh"


@dataclass
class TTSToolsConfig:
    provider: str = "mock"  # mock | gpt_sovits | cosyvoice
    voice_id: str = "default"
    gpt_sovits: GptSoVitsConfig = field(default_factory=GptSoVitsConfig)
    cosyvoice: CosyVoiceConfig = field(default_factory=CosyVoiceConfig)


def _parse_comfyui(data: dict) -> ComfyUIConfig:
    return ComfyUIConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or "http://localhost:8188",
        checkpoint=data.get("checkpoint", ComfyUIConfig.checkpoint),
        steps=int(data.get("steps", 20)),
        cfg=float(data.get("cfg", 7.0)),
        sampler_name=data.get("samplerName") or data.get("sampler_name") or "euler",
        scheduler=data.get("scheduler", "normal"),
        negative_prompt=data.get("negativePrompt")
        or data.get("negative_prompt")
        or ComfyUIConfig.negative_prompt,
        timeout=float(data.get("timeoutSeconds", data.get("timeout", 300))),
        poll_interval=float(
            data.get("pollIntervalSeconds", data.get("poll_interval", 1.0))
        ),
        workflow_path=data.get("workflowPath") or data.get("workflow_path"),
    )


def load_image_tools_from_file(path: Path) -> ImageToolsConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    image = data.get("image", {}) or {}
    return ImageToolsConfig(
        provider=str(image.get("provider", "mock")).lower(),
        comfyui=_parse_comfyui(image.get("comfyui", {}) or {}),
    )


@lru_cache
def get_image_tools_config() -> ImageToolsConfig:
    path = settings.tools_config_path
    if path.exists():
        try:
            return load_image_tools_from_file(path)
        except (json.JSONDecodeError, ValueError, OSError):
            pass
    # 找不到或解析失敗 -> 退回 .env 設定
    return ImageToolsConfig(
        provider=settings.image_adapter.lower(),
        comfyui=ComfyUIConfig(base_url=settings.comfyui_base_url),
    )


def _parse_gpt_sovits(data: dict) -> GptSoVitsConfig:
    return GptSoVitsConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or "http://localhost:9880",
        reference_audio=data.get("referenceAudio") or data.get("reference_audio") or "",
        prompt_text=data.get("promptText") or data.get("prompt_text") or "",
        language=data.get("language", "zh"),
    )


def _parse_cosyvoice(data: dict) -> CosyVoiceConfig:
    return CosyVoiceConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or "http://localhost:50000",
        language=data.get("language", "zh"),
    )


def load_tts_tools_from_file(path: Path) -> TTSToolsConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    tts = data.get("tts", {}) or {}
    return TTSToolsConfig(
        provider=str(tts.get("provider", "mock")).lower(),
        voice_id=tts.get("voiceId") or tts.get("voice_id") or "default",
        gpt_sovits=_parse_gpt_sovits(tts.get("gptSovits", {}) or {}),
        cosyvoice=_parse_cosyvoice(tts.get("cosyvoice", {}) or {}),
    )


@lru_cache
def get_tts_tools_config() -> TTSToolsConfig:
    path = settings.tools_config_path
    if path.exists():
        try:
            return load_tts_tools_from_file(path)
        except (json.JSONDecodeError, ValueError, OSError):
            pass
    return TTSToolsConfig(provider=settings.tts_adapter.lower())
