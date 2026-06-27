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
