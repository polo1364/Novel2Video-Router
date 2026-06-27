"""GPT-SoVITS / CosyVoice TTS adapter（stub）。

預留接本地中文 TTS。MVP 未啟用。
真實串接：POST {base_url} 帶入文字與參考音色，取得 wav 後存到 out_path。
"""
from __future__ import annotations

from pathlib import Path

from ..base import AudioResult
from .base import TTSAdapter


class GptSoVitsAdapter(TTSAdapter):
    name = "gpt_sovits"

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        raise NotImplementedError(
            "GptSoVitsAdapter 尚未實作（第二階段）。請將 TTS_ADAPTER 設為 mock。"
        )
