"""MoviePy 影片合成 adapter（可選）。

需安裝 requirements-optional.txt（moviepy、numpy）。
預設使用 FFmpeg adapter；將 VIDEO_ADAPTER 設為 moviepy 才會用到此實作。
提供與 FFmpeg adapter 相同的能力：圖片 + 旁白 + 字幕 + 簡單 Ken Burns，以及多章合併。
"""
from __future__ import annotations

from pathlib import Path

from ..base import ComposeShot, VideoResult
from .base import VideoAdapter
from .subtitles import render_subtitle


class MoviePyVideoAdapter(VideoAdapter):
    name = "moviepy"

    def compose(
        self,
        shots: list[ComposeShot],
        out_path: Path,
        width: int,
        height: int,
        fps: int,
        bgm_path: Path | None = None,
        bgm_volume: float = 0.2,
        ducking_enabled: bool = False,
    ) -> VideoResult:
        # BGM 預留：第一版不啟用（bgm_path 預設為 None）。
        try:
            from moviepy import (  # type: ignore
                AudioFileClip,
                CompositeVideoClip,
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
        for i, shot in enumerate(shots):
            dur = self._duration(shot, AudioFileClip)

            base = ImageClip(str(shot.image_path)).with_duration(dur)
            base = base.resized((width, height))
            # 簡單 Ken Burns：隨時間緩慢放大
            base = base.resized(lambda t: 1.0 + 0.04 * (t / max(dur, 0.1)))
            base = base.with_position("center")

            layers = [base]
            overlay = render_subtitle(
                shot.subtitle, width, height, out_path.parent / f"_sub_{i}.png"
            )
            if overlay is not None:
                layers.append(
                    ImageClip(str(overlay)).with_duration(dur).with_position((0, 0))
                )

            clip = CompositeVideoClip(layers, size=(width, height)).with_duration(dur)
            if shot.audio_path and Path(shot.audio_path).exists():
                clip = clip.with_audio(AudioFileClip(str(shot.audio_path)))
            clips.append(clip)
            total += dur

        final = concatenate_videoclips(clips, method="compose")
        final.write_videofile(
            str(out_path), fps=fps, codec="libx264", audio_codec="aac"
        )
        return VideoResult(
            path=out_path, duration=round(total, 2), resolution=f"{width}x{height}"
        )

    def concat_videos(
        self, video_paths: list[Path], out_path: Path
    ) -> VideoResult:
        from moviepy import VideoFileClip, concatenate_videoclips  # type: ignore

        paths = [p for p in video_paths if Path(p).exists()]
        if not paths:
            raise ValueError("沒有可合併的影片。")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        clips = [VideoFileClip(str(p)) for p in paths]
        final = concatenate_videoclips(clips, method="compose")
        final.write_videofile(
            str(out_path), codec="libx264", audio_codec="aac"
        )
        total = sum(c.duration for c in clips)
        w, h = clips[0].size
        return VideoResult(
            path=out_path, duration=round(total, 2), resolution=f"{w}x{h}"
        )

    @staticmethod
    def _duration(shot: ComposeShot, audio_cls) -> float:
        if shot.audio_path and Path(shot.audio_path).exists():
            try:
                return float(audio_cls(str(shot.audio_path)).duration)
            except Exception:  # noqa: BLE001
                pass
        return max(0.5, float(shot.duration or 2.0))
