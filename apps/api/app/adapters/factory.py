"""依設定回傳對應 adapter 實例。預設全部使用 mock / ffmpeg。"""
from __future__ import annotations

from ..config import settings
from ..llm_config import get_llm_config
from ..tools_config import get_image_tools_config, get_tts_tools_config
from .image.base import ImageAdapter
from .llm.base import LLMAdapter
from .tts.base import TTSAdapter
from .video.base import VideoAdapter


def get_llm_adapter() -> LLMAdapter:
    if settings.force_mock:
        from .llm.mock import MockLLMAdapter

        return MockLLMAdapter()
    cfg = get_llm_config()
    if cfg.provider == "ollama":
        from .llm.ollama import OllamaLLMAdapter

        return OllamaLLMAdapter(cfg)
    from .llm.mock import MockLLMAdapter

    return MockLLMAdapter()


def get_image_adapter() -> ImageAdapter:
    if settings.force_mock:
        from .image.mock import MockImageAdapter

        return MockImageAdapter()
    cfg = get_image_tools_config()
    if cfg.provider == "comfyui":
        from .image.comfyui import ComfyUIAdapter

        return ComfyUIAdapter(cfg.comfyui)
    from .image.mock import MockImageAdapter

    return MockImageAdapter()


def get_tts_adapter() -> TTSAdapter:
    cfg = get_tts_tools_config()
    if settings.force_mock:
        from .tts.mock import MockTTSAdapter

        return MockTTSAdapter(settings.ffmpeg_bin, cfg.mock.default_duration)
    if cfg.provider == "gpt_sovits":
        from .tts.gpt_sovits import GptSoVitsAdapter

        return GptSoVitsAdapter(cfg.gpt_sovits)
    if cfg.provider == "cosyvoice":
        from .tts.cosyvoice import CosyVoiceAdapter

        return CosyVoiceAdapter(cfg.cosyvoice)
    if cfg.provider == "chattts":
        from .tts.chattts import ChatTTSAdapter

        return ChatTTSAdapter(cfg.chattts)
    from .tts.mock import MockTTSAdapter

    return MockTTSAdapter(settings.ffmpeg_bin, cfg.mock.default_duration)


def get_video_adapter() -> VideoAdapter:
    choice = settings.video_adapter.lower()
    if choice == "moviepy":
        from .video.moviepy_adapter import MoviePyVideoAdapter

        return MoviePyVideoAdapter()
    from .video.ffmpeg_adapter import FFmpegVideoAdapter

    return FFmpegVideoAdapter(settings.ffmpeg_bin, settings.ffprobe_bin)
