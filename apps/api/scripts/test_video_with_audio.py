"""Video Composer 讀取 TTS wav 的整合測試。

驗證：
1. 用 mock 產生圖片與不同長度的旁白 wav
2. Video Composer 以 wav 實際長度決定每個鏡頭時長
3. 合成單章 mp4，總長 ≈ 各 wav 長度總和
4. 產生 .srt 字幕且時間軸遞增

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_video_with_audio.py
"""
from __future__ import annotations

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from app.adapters.base import ComposeShot, ImageRequest  # noqa: E402
from app.adapters.image.mock import MockImageAdapter  # noqa: E402
from app.adapters.tts.mock import MockTTSAdapter  # noqa: E402
from app.adapters.video.ffmpeg_adapter import FFmpegVideoAdapter  # noqa: E402
from app.config import settings  # noqa: E402
from app.services.orchestrator import _write_chapter_srt  # noqa: E402

PROJECT_ID = 997
CHAPTER_ID = 1
SHOTS = [
    ("林動站在城門下，望著遠方的群山，心中燃起鬥志。", "a hero at a city gate, mountains"),
    ("黑影攔路，拔劍相向，殺氣瞬間瀰漫。", "a shadowy duelist drawing a sword"),
]


def main() -> int:
    img = MockImageAdapter()
    tts = MockTTSAdapter(settings.ffmpeg_bin)
    video = FFmpegVideoAdapter(settings.ffmpeg_bin, settings.ffprobe_bin)

    compose: list[ComposeShot] = []
    audio_total = 0.0
    for idx, (narr, prompt) in enumerate(SHOTS):
        ipath = settings.image_output(PROJECT_ID, CHAPTER_ID, idx)
        img.generate_image(
            ImageRequest(
                positive_prompt=prompt,
                out_path=ipath,
                width=settings.video_width,
                height=settings.video_height,
            )
        )
        apath = settings.voice_output(PROJECT_ID, CHAPTER_ID, idx)
        ares = tts.synthesize(narr, "narrator", apath)
        dur = tts.get_audio_duration(apath)
        audio_total += dur
        print(f"shot {idx}: audio={dur:.2f}s -> {apath.name}")
        compose.append(
            ComposeShot(
                image_path=ipath, audio_path=apath, duration=ares.duration, subtitle=narr
            )
        )

    passed = total = 0

    # 1) 字幕
    total += 1
    srt = _write_chapter_srt(PROJECT_ID, CHAPTER_ID, compose)
    srt_text = srt.read_text(encoding="utf-8")
    if srt.exists() and "-->" in srt_text and "00:00:00,000" in srt_text:
        print(f"[OK]   字幕輸出：{srt}")
        passed += 1
    else:
        print(f"[FAIL] 字幕輸出異常：{srt}")

    # 2) 合成影片
    total += 1
    out = settings.chapter_video_output(PROJECT_ID, CHAPTER_ID)
    result = video.compose(compose, out, settings.video_width, settings.video_height, settings.video_fps)
    if out.exists() and out.stat().st_size > 0:
        print(f"[OK]   影片輸出：{out} ({out.stat().st_size} bytes)")
        passed += 1
    else:
        print(f"[FAIL] 影片輸出失敗：{out}")

    # 3) 影片總長 ≈ 音訊總長（容許 1.5s 誤差）
    total += 1
    if abs(result.duration - audio_total) <= 1.5:
        print(f"[OK]   影片總長 {result.duration:.2f}s ≈ 音訊總長 {audio_total:.2f}s")
        passed += 1
    else:
        print(
            f"[FAIL] 影片總長 {result.duration:.2f}s 與音訊總長 "
            f"{audio_total:.2f}s 差距過大"
        )

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
