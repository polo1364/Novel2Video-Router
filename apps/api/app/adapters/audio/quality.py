"""Audio Quality Processor：用 FFmpeg 對單段 wav 做響度正規化與尾端靜音。

- loudness normalization（loudnorm，target LUFS 預設 -16）
- 尾端加入 silence padding（apad，預設 0.3 秒）
- 處理失敗 → 保留原始 wav、回報 warning，不中斷 pipeline。
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AudioQualityResult:
    loudness_normalized: bool
    silence_padding: float
    duration: float
    warnings: list[str] = field(default_factory=list)


def probe_duration(path: Path, ffprobe_bin: str = "ffprobe") -> float:
    try:
        out = subprocess.run(
            [
                ffprobe_bin, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        return float(out.stdout.decode().strip())
    except (ValueError, OSError):
        return 0.0


def process_file(
    path: Path,
    *,
    enabled: bool = True,
    loudness_normalization: bool = True,
    target_lufs: float = -16.0,
    silence_padding: float = 0.3,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
) -> AudioQualityResult:
    """就地處理 wav（loudnorm + apad）。失敗則保留原檔。"""
    path = Path(path)
    base_dur = probe_duration(path, ffprobe_bin)
    if not enabled:
        return AudioQualityResult(False, 0.0, base_dur, [])
    if not path.exists():
        return AudioQualityResult(False, 0.0, 0.0, ["音訊不存在，略過處理"])

    filters: list[str] = []
    if loudness_normalization:
        filters.append(f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11")
    if silence_padding and silence_padding > 0:
        filters.append(f"apad=pad_dur={silence_padding}")
    if not filters:
        return AudioQualityResult(False, 0.0, base_dur, [])

    tmp = path.with_suffix(".proc.wav")
    cmd = [
        ffmpeg_bin, "-y", "-i", str(path),
        "-af", ",".join(filters),
        "-c:a", "pcm_s16le", str(tmp),
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    new_dur = probe_duration(tmp, ffprobe_bin) if tmp.exists() else 0.0

    if proc.returncode == 0 and tmp.exists() and new_dur > 0:
        try:
            os.replace(tmp, path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            return AudioQualityResult(
                False, 0.0, base_dur, [f"取代原檔失敗，保留原始 wav：{exc}"]
            )
        return AudioQualityResult(
            loudness_normalization, silence_padding, round(new_dur, 2), []
        )

    # 失敗：保留原始
    tmp.unlink(missing_ok=True)
    tail = proc.stderr.decode("utf-8", errors="ignore")[-300:]
    return AudioQualityResult(
        False, 0.0, base_dur, [f"音訊處理失敗，保留原始 wav：{tail}"]
    )
