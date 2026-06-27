"""CosyVoice TTS adapter（stub，第二階段實作）。

設定格式見 config/tools.json 的 tts.cosyvoice：
  baseUrl   CosyVoice API 位址（如 http://localhost:50000）
  language  合成語言（如 zh / en）

TODO(stage2):
  1. 依 voice_id 對應到 CosyVoice 的 speaker / 音色。
  2. 呼叫 CosyVoice API（zero-shot / sft 模式）取得合成 wav。
  3. 將回傳音訊寫入 out_path，並取得實際時長。
  4. 加入逾時、重試與錯誤處理。
"""
from __future__ import annotations

from pathlib import Path

from ...tools_config import CosyVoiceConfig
from ..base import AudioResult
from .base import TTSAdapter


class CosyVoiceAdapter(TTSAdapter):
    name = "cosyvoice"

    def __init__(self, config: CosyVoiceConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        raise NotImplementedError(
            "CosyVoiceAdapter 尚未實作（第二階段）。請將 tools.json 的 "
            "tts.provider 設為 mock。"
        )
