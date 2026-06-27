"""FFmpeg 影片合成 adapter（MVP 預設）。

流程：
1. 每個鏡頭用 loop 靜態圖 + 音訊 編碼成一段 mp4（統一尺寸 / fps / 編碼）。
2. 用 concat demuxer 串接所有段落成最終 mp4。

僅依賴系統的 ffmpeg，不需要任何 Python 影音套件。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..base import ComposeShot, VideoResult
from .base import VideoAdapter


class FFmpegVideoAdapter(VideoAdapter):
    name = "ffmpeg"

    def __init__(self, ffmpeg_bin: str = "ffmpeg"):
        self.ffmpeg_bin = ffmpeg_bin

    def compose(
        self,
        shots: list[ComposeShot],
        out_path: Path,
        width: int,
        height: int,
        fps: int,
    ) -> VideoResult:
        if not shots:
            raise ValueError("沒有任何鏡頭可合成影片。")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        seg_dir = out_path.parent / "_segments"
        seg_dir.mkdir(parents=True, exist_ok=True)

        vf = (
            f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        )

        segments: list[Path] = []
        total_duration = 0.0
        for i, shot in enumerate(shots):
            seg = seg_dir / f"segment_{i:04d}.mp4"
            duration = max(0.5, float(shot.duration or 2.0))
            cmd = [self.ffmpeg_bin, "-y", "-loop", "1", "-i", str(shot.image_path)]

            if shot.audio_path and Path(shot.audio_path).exists():
                cmd += ["-i", str(shot.audio_path)]
            else:
                cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]

            cmd += [
                "-t",
                str(duration),
                "-c:v",
                "libx264",
                "-tune",
                "stillimage",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps),
                "-vf",
                vf,
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-shortest",
                str(seg),
            ]
            _run(cmd)
            segments.append(seg)
            total_duration += duration

        list_file = seg_dir / "concat.txt"
        list_file.write_text(
            "\n".join(f"file '{s.resolve().as_posix()}'" for s in segments),
            encoding="utf-8",
        )

        concat_cmd = [
            self.ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c",
            "copy",
            str(out_path),
        ]
        _run(concat_cmd)

        return VideoResult(
            path=out_path,
            duration=round(total_duration, 2),
            resolution=f"{width}x{height}",
        )


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", errors="ignore")[-800:]
        raise RuntimeError(
            f"FFmpeg 失敗 (code={proc.returncode}):\n{' '.join(cmd)}\n{tail}"
        )
