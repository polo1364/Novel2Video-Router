"""ChatTTS TTS adapter（stub，第二階段實作）。

設定格式見 config/tools.json 的 tts.providers.chattts：
  baseUrl        ChatTTS API 位址（如 http://127.0.0.1:9966）
  defaultVoiceId 預設音色 / speaker id
  language       合成語言（如 zh / en）

TODO(stage2):
  1. 依 voice_id 對應 ChatTTS 的 speaker embedding / seed。
  2. 呼叫 ChatTTS API 取得合成 wav（注意 ChatTTS 偏口語、可加 oral / laugh 控制）。
  3. 將回傳音訊寫入 out_path，並以 get_audio_duration 取得實際時長。
  4. 加入逾時、重試與錯誤處理。
"""
from __future__ import annotations

from pathlib import Path

import httpx

from ...tools_config import ChatTTSConfig
from ..base import AudioResult
from .base import TTSAdapter


class ChatTTSAdapter(TTSAdapter):
    name = "chattts"

    def __init__(self, config: ChatTTSConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def health_check(self) -> bool:
        """stub：嘗試連線 ChatTTS 服務（第二階段再校正端點）。"""
        try:
            resp = httpx.get(self.base_url, timeout=5)
            return resp.status_code < 500
        except httpx.HTTPError:
            return False

    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        raise NotImplementedError(
            "ChatTTSAdapter 尚未實作（第二階段）。請將 tools.json 的 "
            "tts.defaultProvider 設為 mock。"
        )
