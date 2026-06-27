"""Video + Audio Quality 整合測試。

驗證：
- mock 圖片 + mock 音訊經音訊品質處理（loudnorm + padding）後可合成影片。
- 影片總長 ≈ 各 shot 處理後音訊長度總和（padding 後仍正確）。
- 字幕每行 <= 22 字、標點不置首。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_video_audio_quality.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from app.adapters.audio import quality as audio_quality  # noqa: E402
from app.adapters.base import ComposeShot  # noqa: E402
from app.adapters.image.mock import MockImageAdapter  # noqa: E402
from app.adapters.tts.mock import MockTTSAdapter  # noqa: E402
from app.adapters.video.ffmpeg_adapter import FFmpegVideoAdapter  # noqa: E402
from app.adapters.video.subtitle_format import (  # noqa: E402
    _NO_LINE_START,
    format_subtitle_lines,
)
from app.config import settings  # noqa: E402

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -> {detail}" if detail else ""))


def main() -> int:
    padding = 0.3
    narrations = [
        "夜色深沉，少年獨自走在山谷之間，思索著未來的方向。",
        "風起時，他抬頭望向遠方那座沉睡千年的古城。",
    ]
    img = MockImageAdapter()
    tts = MockTTSAdapter(settings.ffmpeg_bin)
    video = FFmpegVideoAdapter(settings.ffmpeg_bin, settings.ffprobe_bin)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        compose: list[ComposeShot] = []
        expected_total = 0.0
        for i, text in enumerate(narrations):
            ipath = tmp / f"img_{i}.png"
            apath = tmp / f"aud_{i}.wav"
            img.generate(text, ipath, settings.video_width, settings.video_height)
            res = tts.synthesize(text, "narrator", apath)
            aq = audio_quality.process_file(
                apath,
                enabled=True,
                loudness_normalization=True,
                target_lufs=-16.0,
                silence_padding=padding,
                ffmpeg_bin=settings.ffmpeg_bin,
                ffprobe_bin=settings.ffprobe_bin,
            )
            dur = aq.duration or res.duration
            expected_total += dur
            compose.append(
                ComposeShot(
                    image_path=ipath, audio_path=apath, duration=dur, subtitle=text
                )
            )

        out = tmp / "chapter_q.mp4"
        result = video.compose(
            compose, out, settings.video_width, settings.video_height, settings.video_fps
        )
        check(out.exists(), "影片合成成功", str(out))
        check(abs(result.duration - expected_total) < 0.6,
              "影片總長 ≈ 處理後音訊總和",
              f"video {result.duration:.2f}s vs audio {expected_total:.2f}s")

        # 字幕檢查
        all_lines: list[str] = []
        for cs in compose:
            all_lines.extend(format_subtitle_lines(cs.subtitle, 22, 2))
        check(all(len(ln) <= 22 for ln in all_lines), "字幕每行 <= 22 字",
              str([len(ln) for ln in all_lines]))
        check(all(ln and ln[0] not in _NO_LINE_START for ln in all_lines),
              "字幕標點不置首", str(all_lines))

    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
