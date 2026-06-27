"""GPT-SoVITS TTS adapter（stub，第二階段實作）。

設定格式見 config/tools.json 的 tts.gptSovits：
  baseUrl       GPT-SoVITS API 位址（如 http://localhost:9880）
  referenceAudio 參考音色 wav 路徑（決定 voice 音色）
  promptText    參考音色對應的文字
  language      合成語言（如 zh / en / ja）

TODO(stage2):
  1. 依 voice_id 對應到不同的 referenceAudio / promptText（建立音色表）。
  2. POST {base_url} 帶入 text / 參考音色 / 語言，取得合成 wav。
  3. 將回傳音訊寫入 out_path，並以 ffprobe 取得實際時長。
  4. 加入逾時、重試與錯誤處理。
"""
from __future__ import annotations

from pathlib import Path

from ...tools_config import GptSoVitsConfig
from ..base import AudioResult
from .base import TTSAdapter


class GptSoVitsAdapter(TTSAdapter):
    name = "gpt_sovits"

    def __init__(self, config: GptSoVitsConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        raise NotImplementedError(
            "GptSoVitsAdapter 尚未實作（第二階段）。請將 tools.json 的 "
            "tts.provider 設為 mock。"
        )
