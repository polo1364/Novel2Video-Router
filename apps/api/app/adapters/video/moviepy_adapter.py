"""MoviePy 影片合成 adapter（可選）。

需安裝 requirements-optional.txt（moviepy、numpy）。
預設使用 FFmpeg adapter；將 VIDEO_ADAPTER 設為 moviepy 才會用到此實作。
"""
from __future__ import annotations

from pathlib import Path

from ..base import ComposeShot, VideoResult
from .base import VideoAdapter


class MoviePyVideoAdapter(VideoAdapter):
    name = "moviepy"

    def compose(
        self,
        shots: list[ComposeShot],
        out_path: Path,
        width: int,
        height: int,
        fps: int,
    ) -> VideoResult:
        try:
            from moviepy import (  # type: ignore
                AudioFileClip,
                ImageClip,
                concatenate_videoclips,
            )
        except ImportError as exc:
            raise RuntimeError(
                "未安裝 moviepy。請執行 pip install -r requirements-optional.txt，"
                "或將 VIDEO_ADAPTER 設為 ffmpeg。"
            ) from exc

        if not shots:
            raise ValueError("沒有任何鏡頭可合成影片。")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        clips = []
        total = 0.0
        for shot in shots:
            duration = max(0.5, float(shot.duration or 2.0))
            clip = ImageClip(str(shot.image_path)).with_duration(duration)
            clip = clip.resized((width, height))
            if shot.audio_path and Path(shot.audio_path).exists():
                audio = AudioFileClip(str(shot.audio_path))
                clip = clip.with_audio(audio)
            clips.append(clip)
            total += duration

        final = concatenate_videoclips(clips, method="compose")
        final.write_videofile(
            str(out_path), fps=fps, codec="libx264", audio_codec="aac"
        )

        return VideoResult(
            path=out_path,
            duration=round(total, 2),
            resolution=f"{width}x{height}",
        )
