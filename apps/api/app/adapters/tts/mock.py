"""Mock TTS adapter：用 FFmpeg 產生對應時長的靜音 wav 作為佔位旁白。"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..base import AudioResult
from .base import TTSAdapter


class MockTTSAdapter(TTSAdapter):
    name = "mock"

    def __init__(self, ffmpeg_bin: str = "ffmpeg"):
        self.ffmpeg_bin = ffmpeg_bin

    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        duration = self.estimate_duration(text)

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            str(duration),
            "-c:a",
            "pcm_s16le",
            str(out_path),
        ]
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return AudioResult(
            path=out_path,
            duration=duration,
            meta={
                "adapter": self.name,
                "voice_id": voice_id,
                "text_len": len(text or ""),
            },
        )
