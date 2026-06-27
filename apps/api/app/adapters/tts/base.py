from __future__ import annotations

import abc
from pathlib import Path

from ..base import AudioResult


class TTSAdapter(abc.ABC):
    name = "base"

    @staticmethod
    def estimate_duration(text: str) -> float:
        """估算中文旁白時長：約每秒 4 字，最少 2 秒。"""
        return max(2.0, round(len((text or "").strip()) / 4.0, 1))

    @abc.abstractmethod
    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        """將文字以指定音色合成語音，存到 out_path（wav）。"""
        raise NotImplementedError
