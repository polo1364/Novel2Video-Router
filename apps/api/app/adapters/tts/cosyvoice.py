"""CosyVoice 本地 TTS adapter（真實實作）。

職責（pipeline 只透過 TTSAdapter 介面使用本類別）：
1. normalize：清理 narration（移除 Markdown / 多餘空白 / 修正中文標點）。
2. split：旁白超過 max_chars 時依標點切段。
3. 逐段呼叫 CosyVoice API（集中在 providers/cosyvoice_client.py）。
4. 多段 wav 合併成單一 shot wav（統一格式）。
5. 任何失敗（未啟動 / 連線失敗 / 回傳非音訊 / wav 損壞 / 文字為空 /
   單段失敗）→ 回退 fallbackProvider（預設 MockTTSAdapter 靜音），不中斷 pipeline。

實際 API 請求格式只寫在 providers/cosyvoice_client.py，換版本只改那個檔。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ...tools_config import CosyVoiceConfig
from ..base import AudioResult
from .base import TTSAdapter
from .providers import cosyvoice_client
from .text_normalize import normalize_text, split_for_tts

MAX_CHARS = 120  # 超過此長度的旁白會被切段


class CosyVoiceAdapter(TTSAdapter):
    name = "cosyvoice"

    def __init__(self, config: CosyVoiceConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def health_check(self) -> bool:
        return cosyvoice_client.health_check(self.config)

    def synthesize(
        self, text: str, voice_id: str, out_path: Path
    ) -> AudioResult:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        norm = normalize_text(text)
        text_len = len(norm)

        # 空白文字 → 預設靜音
        if not norm:
            return self._fallback(
                text, voice_id, out_path,
                text_len=0, split_count=0, reason="空白文字",
            )

        segments = split_for_tts(norm, MAX_CHARS)
        try:
            audio_path = self._synthesize_segments(segments, voice_id, out_path)
            dur = self.get_audio_duration(audio_path)
            if dur <= 0:
                raise RuntimeError("輸出音訊不存在或損壞")
            return AudioResult(
                path=out_path,
                duration=round(dur, 2),
                meta=self._meta(
                    is_fallback=False, status="ok",
                    text_len=text_len, split_count=len(segments),
                    sample_rate=self.config.sample_rate, error=None,
                    voice_id=voice_id or self.config.voice_id,
                ),
            )
        except Exception as exc:  # noqa: BLE001 - 任何失敗都回退
            return self._fallback(
                text, voice_id, out_path,
                text_len=text_len, split_count=len(segments), reason=str(exc),
            )

    # === 內部 ===
    def _synthesize_segments(
        self, segments: list[str], voice_id: str, out_path: Path
    ) -> Path:
        ffmpeg_bin = self._ffmpeg_bin()
        if len(segments) == 1:
            return cosyvoice_client.synthesize_segment(
                self.config, segments[0], voice_id, out_path, ffmpeg_bin
            )

        seg_paths: list[Path] = []
        for i, seg in enumerate(segments):
            sp = out_path.with_name(f"{out_path.stem}_seg{i:02d}.wav")
            cosyvoice_client.synthesize_segment(
                self.config, seg, voice_id, sp, ffmpeg_bin
            )
            seg_paths.append(sp)
        self._concat_wavs(seg_paths, out_path, ffmpeg_bin)
        for sp in seg_paths:
            sp.unlink(missing_ok=True)
        return out_path

    @staticmethod
    def _concat_wavs(paths: list[Path], out_path: Path, ffmpeg_bin: str) -> None:
        list_file = out_path.with_name(f"_concat_{out_path.stem}.txt")
        list_file.write_text(
            "\n".join(f"file '{Path(p).resolve().as_posix()}'" for p in paths),
            encoding="utf-8",
        )
        cmd = [
            ffmpeg_bin, "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", str(out_path),
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        list_file.unlink(missing_ok=True)
        if proc.returncode != 0 or not out_path.exists():
            tail = proc.stderr.decode("utf-8", errors="ignore")[-500:]
            raise RuntimeError(f"合併分段音訊失敗：{tail}")

    def _fallback(
        self, text: str, voice_id: str, out_path: Path,
        text_len: int, split_count: int, reason: str,
    ) -> AudioResult:
        """回退到 fallbackProvider（目前支援 mock 靜音）。"""
        from ...config import settings
        from .mock import MockTTSAdapter

        mock = MockTTSAdapter(settings.ffmpeg_bin)
        res = mock.synthesize(text, voice_id, out_path)
        res.meta = self._meta(
            is_fallback=True, status="fallback",
            text_len=text_len, split_count=split_count,
            sample_rate=44100, error=reason[:200],
            voice_id=voice_id or self.config.voice_id,
        )
        return res

    def _meta(
        self, is_fallback: bool, status: str, text_len: int,
        split_count: int, sample_rate: int, error, voice_id: str,
    ) -> dict:
        return {
            "adapter": self.name,
            "provider": self.name,
            "fallbackProvider": self.config.fallback_provider,
            "isFallback": is_fallback,
            "fallback": is_fallback,  # 與既有流程相容
            "status": status,
            "textLength": text_len,
            "splitCount": split_count,
            "sampleRate": sample_rate,
            "voice_id": voice_id,
            "error": error,
        }

    @staticmethod
    def _ffmpeg_bin() -> str:
        from ...config import settings

        return settings.ffmpeg_bin
