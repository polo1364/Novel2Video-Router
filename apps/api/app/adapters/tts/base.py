"""TTS adapter 抽象介面（可切換 mock / gpt_sovits / cosyvoice / chattts）。

公開介面：
- health_check() -> bool
- synthesize(text, voice_id, out_path) -> AudioResult
- synthesize_batch(reqs, project_id) -> list[AudioResult]
- get_audio_duration(audio_path) -> float

synthesize_batch 內建錯誤處理：單張失敗會回退靜音 wav，並記錄到
data/logs/{projectId}/tts_generation.log，不會中斷整批（整章影片）。
"""
from __future__ import annotations

import abc
import subprocess
from pathlib import Path

from ..base import AudioResult, TTSRequest


class TTSAdapter(abc.ABC):
    name = "base"

    @staticmethod
    def estimate_duration(text: str) -> float:
        """估算中文旁白時長：約每秒 4 字，最少 2 秒。"""
        return max(2.0, round(len((text or "").strip()) / 4.0, 1))

    @abc.abstractmethod
    def health_check(self) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        """將文字以指定音色合成語音，存到 out_path（wav）。"""
        raise NotImplementedError

    def get_audio_duration(self, audio_path: Path) -> float:
        """用 ffprobe 取得音訊實際長度（秒）；失敗回傳 0.0。"""
        from ...config import settings

        try:
            out = subprocess.run(
                [
                    settings.ffprobe_bin,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(audio_path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            return float(out.stdout.decode().strip())
        except (ValueError, OSError):
            return 0.0

    def synthesize_batch(
        self, reqs: list[TTSRequest], project_id: int
    ) -> list[AudioResult]:
        from ...logging_utils import get_tts_logger

        log = get_tts_logger(project_id)
        results: list[AudioResult] = []
        for req in reqs:
            try:
                res = self.synthesize(req.text, req.voice_id, req.out_path)
                # 驗證輸出可用（存在且 ffprobe 取得到長度）
                if not req.out_path.exists() or self.get_audio_duration(
                    req.out_path
                ) <= 0:
                    raise RuntimeError("輸出音訊不存在或損壞")
                res.meta.setdefault("provider", self.name)
                res.meta.setdefault(
                    "status", "fallback" if res.meta.get("isFallback") else "ok"
                )
            except Exception as exc:  # noqa: BLE001 - 單段失敗不可中斷整批
                res = self._fallback_silent(req, reason=str(exc))
            self._log_result(log, req, res)
            results.append(res)
        return results

    def _log_result(self, log, req, res: AudioResult) -> None:
        m = res.meta
        is_fb = bool(m.get("isFallback") or m.get("fallback"))
        log.log(
            30 if is_fb else 20,  # WARNING / INFO
            "%s provider=%s fallbackProvider=%s shot=%s textLen=%s split=%s "
            "dur=%.2fs status=%s error=%s -> %s",
            "FALLBACK" if is_fb else "OK",
            m.get("provider", self.name),
            m.get("fallbackProvider"),
            req.shot_id,
            m.get("textLength", len(req.text or "")),
            m.get("splitCount"),
            res.duration,
            m.get("status"),
            m.get("error"),
            res.path,
        )

    def _fallback_silent(self, req: TTSRequest, reason: str) -> AudioResult:
        """任何 adapter 的最後防線：產生靜音 wav。"""
        from ...config import settings
        from .mock import MockTTSAdapter

        res = MockTTSAdapter(settings.ffmpeg_bin).synthesize(
            req.text, req.voice_id, req.out_path
        )
        res.meta.update(
            {
                "provider": self.name,
                "fallbackProvider": "mock",
                "isFallback": True,
                "fallback": True,
                "status": "fallback",
                "textLength": len(req.text or ""),
                "sampleRate": 44100,
                "error": reason[:200],
            }
        )
        return res
