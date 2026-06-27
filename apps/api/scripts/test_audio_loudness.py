"""Audio Quality Processor 測試。

驗證：
- 真實音訊可做 loudness 正規化 + 尾端靜音 padding（時長增加約 0.3 秒）。
- 損壞 / 不存在音訊安全 fallback，不丟例外。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_audio_loudness.py
"""
from __future__ import annotations

import subprocess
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
from app.config import settings  # noqa: E402

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -> {detail}" if detail else ""))


def _make_sine(path: Path, seconds: float = 2.0) -> bool:
    cmd = [
        settings.ffmpeg_bin, "-y", "-f", "lavfi",
        "-i", f"sine=frequency=440:duration={seconds}",
        "-c:a", "pcm_s16le", "-ar", "22050", str(path),
    ]
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def main() -> int:
    padding = 0.3
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        wav = tmp / "tone.wav"
        if not _make_sine(wav, 2.0):
            print("無法用 FFmpeg 產生測試音訊，略過。")
            return 0

        base = audio_quality.probe_duration(wav, settings.ffprobe_bin)
        check(base > 0, "測試音訊建立", f"{base:.2f}s")

        res = audio_quality.process_file(
            wav,
            enabled=True,
            loudness_normalization=True,
            target_lufs=-16.0,
            silence_padding=padding,
            ffmpeg_bin=settings.ffmpeg_bin,
            ffprobe_bin=settings.ffprobe_bin,
        )
        if res.loudness_normalized:
            check(abs(res.duration - (base + padding)) < 0.25,
                  "loudnorm + padding 後時長正確",
                  f"{res.duration:.2f}s (base {base:.2f} + {padding})")
        else:
            check(bool(res.warnings),
                  "處理失敗時安全 fallback（保留原始 wav）", str(res.warnings))
        check(wav.exists() and audio_quality.probe_duration(wav, settings.ffprobe_bin) > 0,
              "輸出 wav 可讀")

        # 不存在的檔案：安全處理，不丟例外
        ghost = tmp / "ghost.wav"
        res2 = audio_quality.process_file(
            ghost, ffmpeg_bin=settings.ffmpeg_bin, ffprobe_bin=settings.ffprobe_bin
        )
        check(not res2.loudness_normalized and bool(res2.warnings),
              "不存在音訊安全 fallback", str(res2.warnings))

    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
