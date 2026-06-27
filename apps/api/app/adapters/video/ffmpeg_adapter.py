"""FFmpeg 影片合成 adapter（MVP 預設）。

每個鏡頭：
- 一張圖片 + 一段旁白音訊。
- 畫面長度依音訊實際長度（ffprobe 量測），無音訊則用 shot.duration。
- Ken Burns：對背景做緩慢 zoom（zoompan）。
- 字幕：用 Pillow 產生透明字幕疊圖，以 overlay 疊在背景上（固定不隨 Ken Burns 移動）。

合成流程：每個鏡頭編成一段 mp4，再用 concat demuxer 串成單章影片；
多章影片可再用 concat_videos 合併成完整影片。
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..base import ComposeShot, VideoResult
from .base import VideoAdapter
from .subtitles import render_subtitle


class FFmpegVideoAdapter(VideoAdapter):
    name = "ffmpeg"

    def __init__(self, ffmpeg_bin: str = "ffmpeg", ffprobe_bin: str = "ffprobe"):
        self.ffmpeg_bin = ffmpeg_bin
        self.ffprobe_bin = ffprobe_bin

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
        if not shots:
            raise ValueError("沒有任何鏡頭可合成影片。")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        work = out_path.parent / f"_work_{out_path.stem}"
        work.mkdir(parents=True, exist_ok=True)

        segments: list[Path] = []
        total = 0.0
        for i, shot in enumerate(shots):
            seg = work / f"seg_{i:04d}.mp4"
            dur = self._shot_duration(shot)
            self._render_segment(shot, seg, width, height, fps, dur, i)
            segments.append(seg)
            total += dur

        self._concat_demux(segments, out_path)
        # BGM 預留：第一版預設不傳入 bgm_path，故不會啟用
        if bgm_path and Path(bgm_path).exists():
            self._mix_bgm(out_path, Path(bgm_path), bgm_volume, ducking_enabled)
        shutil.rmtree(work, ignore_errors=True)
        return VideoResult(
            path=out_path,
            duration=round(total, 2),
            resolution=f"{width}x{height}",
        )

    def _mix_bgm(
        self, video_path: Path, bgm_path: Path, volume: float, ducking: bool
    ) -> None:
        """把 BGM 混入影片音軌（循環至影片長度、可選 ducking）。失敗則保留原影片。"""
        tmp = video_path.with_name(f"{video_path.stem}_bgm.mp4")
        if ducking:
            fc = (
                f"[1:a]volume={volume}[bg];"
                f"[bg][0:a]sidechaincompress=threshold=0.05:ratio=8[bgduck];"
                f"[0:a][bgduck]amix=inputs=2:duration=first:dropout_transition=0[a]"
            )
        else:
            fc = (
                f"[1:a]volume={volume}[bg];"
                f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=0[a]"
            )
        cmd = [
            self.ffmpeg_bin, "-y", "-i", str(video_path),
            "-stream_loop", "-1", "-i", str(bgm_path),
            "-filter_complex", fc,
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(tmp),
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 0 and tmp.exists():
            tmp.replace(video_path)
        else:
            tmp.unlink(missing_ok=True)

    def concat_videos(
        self, video_paths: list[Path], out_path: Path
    ) -> VideoResult:
        paths = [p for p in video_paths if Path(p).exists()]
        if not paths:
            raise ValueError("沒有可合併的影片。")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self._concat_demux(paths, out_path)
        total = sum(self._probe_duration(p) for p in paths)
        w, h = self._probe_resolution(paths[0])
        return VideoResult(
            path=out_path, duration=round(total, 2), resolution=f"{w}x{h}"
        )

    # === 內部 ===
    def _shot_duration(self, shot: ComposeShot) -> float:
        if shot.audio_path and Path(shot.audio_path).exists():
            d = self._probe_duration(Path(shot.audio_path))
            if d > 0:
                return d
        return max(0.5, float(shot.duration or 2.0))

    def _render_segment(
        self,
        shot: ComposeShot,
        seg: Path,
        width: int,
        height: int,
        fps: int,
        dur: float,
        index: int,
    ) -> None:
        frames = max(1, round(dur * fps))
        w2, h2 = width * 2, height * 2

        # Ken Burns：偶數鏡頭緩慢推近，奇數鏡頭緩慢拉遠
        if index % 2 == 0:
            zexpr = "min(zoom+0.0012,1.12)"
        else:
            zexpr = "if(eq(on,0),1.12,max(zoom-0.0012,1.0))"
        kb = (
            f"scale={w2}:{h2}:force_original_aspect_ratio=increase,"
            f"crop={w2}:{h2},"
            f"zoompan=z='{zexpr}':d={frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={width}x{height}:fps={fps}"
        )

        overlay = render_subtitle(
            shot.subtitle, width, height, seg.with_suffix(".sub.png")
        )

        cmd = [self.ffmpeg_bin, "-y", "-loop", "1", "-i", str(shot.image_path)]
        if overlay is not None:
            cmd += ["-loop", "1", "-i", str(overlay)]

        has_audio = bool(shot.audio_path and Path(shot.audio_path).exists())
        if has_audio:
            cmd += ["-i", str(shot.audio_path)]
            audio_idx = 2 if overlay is not None else 1
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            audio_idx = 2 if overlay is not None else 1

        if overlay is not None:
            fc = f"[0:v]{kb}[bg];[bg][1:v]overlay=0:0,format=yuv420p[v]"
        else:
            fc = f"[0:v]{kb},format=yuv420p[v]"

        cmd += [
            "-t",
            f"{dur:.3f}",
            "-filter_complex",
            fc,
            "-map",
            "[v]",
            "-map",
            f"{audio_idx}:a",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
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

    def _concat_demux(self, paths: list[Path], out_path: Path) -> None:
        list_file = out_path.parent / f"_concat_{out_path.stem}.txt"
        list_file.write_text(
            "\n".join(f"file '{Path(p).resolve().as_posix()}'" for p in paths),
            encoding="utf-8",
        )
        cmd = [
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
        _run(cmd)
        list_file.unlink(missing_ok=True)

    def _probe_duration(self, path: Path) -> float:
        try:
            out = subprocess.run(
                [
                    self.ffprobe_bin,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            return float(out.stdout.decode().strip())
        except (ValueError, OSError):
            return 0.0

    def _probe_resolution(self, path: Path) -> tuple[int, int]:
        try:
            out = subprocess.run(
                [
                    self.ffprobe_bin,
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height",
                    "-of",
                    "csv=s=x:p=0",
                    str(path),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            w, h = out.stdout.decode().strip().split("x")
            return int(w), int(h)
        except (ValueError, OSError):
            return 0, 0


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", errors="ignore")[-1000:]
        raise RuntimeError(
            f"FFmpeg 失敗 (code={proc.returncode}):\n{' '.join(cmd)}\n{tail}"
        )
