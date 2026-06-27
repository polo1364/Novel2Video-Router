"""從 config/tools.json 載入外部工具設定（ComfyUI 等）。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .config import settings


@dataclass
class ComfyUIConfig:
    base_url: str = "http://127.0.0.1:8188"
    checkpoint: str = "v1-5-pruned-emaonly.safetensors"
    width: int = 1280
    height: int = 720
    steps: int = 25
    cfg: float = 7.0
    sampler_name: str = "euler"
    scheduler: str = "normal"
    negative_prompt: str = (
        "lowres, bad anatomy, bad hands, watermark, text, blurry"
    )
    timeout: float = 300.0
    poll_interval: float = 1.0
    workflow_path: str | None = "config/comfyui/workflows/text2image_api.json"


@dataclass
class ImageToolsConfig:
    provider: str = "mock"  # mock | comfyui
    comfyui: ComfyUIConfig = field(default_factory=ComfyUIConfig)


@dataclass
class MockTTSConfig:
    default_duration: float = 5.0


@dataclass
class GptSoVitsConfig:
    base_url: str = "http://127.0.0.1:9880"
    voice_id: str = "narrator"
    reference_audio: str = ""
    prompt_text: str = ""
    language: str = "zh"
    speed: float = 1.0
    sample_rate: int = 32000
    fallback_provider: str = "mock"


@dataclass
class CosyVoiceConfig:
    base_url: str = "http://127.0.0.1:50000"
    voice_id: str = "narrator"
    language: str = "zh"
    speed: float = 1.0
    sample_rate: int = 22050
    fallback_provider: str = "mock"


@dataclass
class ChatTTSConfig:
    base_url: str = "http://127.0.0.1:9966"
    voice_id: str = "narrator"
    language: str = "zh"
    speed: float = 1.0
    sample_rate: int = 24000
    fallback_provider: str = "mock"


@dataclass
class TTSToolsConfig:
    provider: str = "mock"  # mock | gpt_sovits | cosyvoice | chattts
    voice_id: str = "narrator"  # 目前 provider 的預設音色
    mock: MockTTSConfig = field(default_factory=MockTTSConfig)
    gpt_sovits: GptSoVitsConfig = field(default_factory=GptSoVitsConfig)
    cosyvoice: CosyVoiceConfig = field(default_factory=CosyVoiceConfig)
    chattts: ChatTTSConfig = field(default_factory=ChatTTSConfig)


def _parse_comfyui(data: dict) -> ComfyUIConfig:
    return ComfyUIConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or ComfyUIConfig.base_url,
        checkpoint=data.get("checkpoint", ComfyUIConfig.checkpoint),
        width=int(data.get("width", ComfyUIConfig.width)),
        height=int(data.get("height", ComfyUIConfig.height)),
        steps=int(data.get("steps", ComfyUIConfig.steps)),
        cfg=float(data.get("cfg", ComfyUIConfig.cfg)),
        sampler_name=(
            data.get("sampler")
            or data.get("samplerName")
            or data.get("sampler_name")
            or ComfyUIConfig.sampler_name
        ),
        scheduler=data.get("scheduler", ComfyUIConfig.scheduler),
        negative_prompt=data.get("negativePrompt")
        or data.get("negative_prompt")
        or ComfyUIConfig.negative_prompt,
        timeout=float(data.get("timeoutSeconds", data.get("timeout", 300))),
        poll_interval=float(
            data.get("pollIntervalSeconds", data.get("poll_interval", 1.0))
        ),
        workflow_path=(
            data.get("workflowPath")
            if "workflowPath" in data
            else data.get("workflow_path", ComfyUIConfig.workflow_path)
        ),
    )


def _parse_image(image: dict) -> ImageToolsConfig:
    # 新格式：defaultProvider + providers
    if "providers" in image or "defaultProvider" in image:
        provider = str(image.get("defaultProvider", "mock")).lower()
        providers = image.get("providers", {}) or {}
        return ImageToolsConfig(
            provider=provider,
            comfyui=_parse_comfyui(providers.get("comfyui", {}) or {}),
        )
    # 舊格式：provider + comfyui
    return ImageToolsConfig(
        provider=str(image.get("provider", "mock")).lower(),
        comfyui=_parse_comfyui(image.get("comfyui", {}) or {}),
    )


def load_image_tools_from_file(path: Path) -> ImageToolsConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    return _parse_image(data.get("image", {}) or {})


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


def _voice(data: dict, default: str = "narrator") -> str:
    return data.get("defaultVoiceId") or data.get("voiceId") or data.get("voice_id") or default


def _parse_mock_tts(data: dict) -> MockTTSConfig:
    return MockTTSConfig(
        default_duration=float(
            data.get("defaultDurationSeconds", data.get("default_duration", 5.0))
        )
    )


def _fallback(data: dict, default: str = "mock") -> str:
    return data.get("fallbackProvider") or data.get("fallback_provider") or default


def _parse_gpt_sovits(data: dict) -> GptSoVitsConfig:
    return GptSoVitsConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or GptSoVitsConfig.base_url,
        voice_id=_voice(data),
        reference_audio=data.get("referenceAudio") or data.get("reference_audio") or "",
        prompt_text=data.get("promptText") or data.get("prompt_text") or "",
        language=data.get("language", "zh"),
        speed=float(data.get("speed", GptSoVitsConfig.speed)),
        sample_rate=int(data.get("sampleRate", data.get("sample_rate", GptSoVitsConfig.sample_rate))),
        fallback_provider=_fallback(data),
    )


def _parse_cosyvoice(data: dict) -> CosyVoiceConfig:
    return CosyVoiceConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or CosyVoiceConfig.base_url,
        voice_id=_voice(data),
        language=data.get("language", "zh"),
        speed=float(data.get("speed", CosyVoiceConfig.speed)),
        sample_rate=int(data.get("sampleRate", data.get("sample_rate", CosyVoiceConfig.sample_rate))),
        fallback_provider=_fallback(data),
    )


def _parse_chattts(data: dict) -> ChatTTSConfig:
    return ChatTTSConfig(
        base_url=data.get("baseUrl") or data.get("base_url") or ChatTTSConfig.base_url,
        voice_id=_voice(data),
        language=data.get("language", "zh"),
        speed=float(data.get("speed", ChatTTSConfig.speed)),
        sample_rate=int(data.get("sampleRate", data.get("sample_rate", ChatTTSConfig.sample_rate))),
        fallback_provider=_fallback(data),
    )


def _parse_tts(tts: dict) -> TTSToolsConfig:
    # 新格式：defaultProvider + providers
    if "providers" in tts or "defaultProvider" in tts:
        provider = str(tts.get("defaultProvider", "mock")).lower()
        providers = tts.get("providers", {}) or {}
        cfg = TTSToolsConfig(
            provider=provider,
            mock=_parse_mock_tts(providers.get("mock", {}) or {}),
            gpt_sovits=_parse_gpt_sovits(providers.get("gpt_sovits", {}) or {}),
            cosyvoice=_parse_cosyvoice(providers.get("cosyvoice", {}) or {}),
            chattts=_parse_chattts(providers.get("chattts", {}) or {}),
        )
    else:
        # 舊格式
        cfg = TTSToolsConfig(
            provider=str(tts.get("provider", "mock")).lower(),
            gpt_sovits=_parse_gpt_sovits(tts.get("gptSovits", {}) or {}),
            cosyvoice=_parse_cosyvoice(tts.get("cosyvoice", {}) or {}),
            chattts=_parse_chattts(tts.get("chattts", {}) or {}),
        )
        cfg.voice_id = tts.get("voiceId") or tts.get("voice_id") or "narrator"
        return cfg

    # 解析目前 provider 的預設音色
    voice_map = {
        "gpt_sovits": cfg.gpt_sovits.voice_id,
        "cosyvoice": cfg.cosyvoice.voice_id,
        "chattts": cfg.chattts.voice_id,
    }
    cfg.voice_id = voice_map.get(cfg.provider, "narrator")
    return cfg


def load_tts_tools_from_file(path: Path) -> TTSToolsConfig:
    data = json.loads(path.read_text(encoding="utf-8"))
    return _parse_tts(data.get("tts", {}) or {})


@lru_cache
def get_tts_tools_config() -> TTSToolsConfig:
    path = settings.tools_config_path
    if path.exists():
        try:
            return load_tts_tools_from_file(path)
        except (json.JSONDecodeError, ValueError, OSError):
            pass
    return TTSToolsConfig(provider=settings.tts_adapter.lower())


# === 音訊品質 / 字幕 / BGM 設定（第 9.6 段）===
@dataclass
class AudioQualityConfig:
    enabled: bool = True
    loudness_normalization: bool = True
    target_lufs: float = -16.0
    silence_padding: float = 0.3


@dataclass
class SubtitleConfig:
    max_chars_per_line: int = 22
    max_lines: int = 2


@dataclass
class BGMConfig:
    enabled: bool = False  # 第一版不啟用
    provider: str = "mock"  # mock | local
    volume: float = 0.2
    ducking: bool = False
    library_path: str = ""


def _load_tools_dict() -> dict:
    path = settings.tools_config_path
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


@lru_cache
def get_audio_quality_config() -> AudioQualityConfig:
    a = _load_tools_dict().get("audio", {}) or {}
    return AudioQualityConfig(
        enabled=bool(a.get("enabled", True)),
        loudness_normalization=bool(
            a.get("loudnessNormalization", a.get("loudness_normalization", True))
        ),
        target_lufs=float(a.get("targetLUFS", a.get("target_lufs", -16.0))),
        silence_padding=float(
            a.get("silencePaddingSeconds", a.get("silence_padding", 0.3))
        ),
    )


@lru_cache
def get_subtitle_config() -> SubtitleConfig:
    s = _load_tools_dict().get("subtitle", {}) or {}
    return SubtitleConfig(
        max_chars_per_line=int(
            s.get("maxCharsPerLine", s.get("max_chars_per_line", 22))
        ),
        max_lines=int(s.get("maxLines", s.get("max_lines", 2))),
    )


@lru_cache
def get_bgm_config() -> BGMConfig:
    b = _load_tools_dict().get("bgm", {}) or {}
    return BGMConfig(
        enabled=bool(b.get("enabled", False)),
        provider=str(b.get("provider", "mock")).lower(),
        volume=float(b.get("volume", 0.2)),
        ducking=bool(b.get("ducking", b.get("duckingEnabled", False))),
        library_path=b.get("libraryPath") or b.get("library_path") or "",
    )
