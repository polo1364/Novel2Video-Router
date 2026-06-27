"""Mock TTS 測試。

驗證：
1. 顯示目前 TTS 設定（provider / voiceId）
2. health_check
3. synthesize 產生 wav（檔案存在、ffprobe 取得長度 > 0）
4. 空白旁白使用設定的 defaultDurationSeconds
5. get_audio_duration 可讀取長度

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_tts_mock.py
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

from app.adapters.tts.mock import MockTTSAdapter  # noqa: E402
from app.config import settings  # noqa: E402
from app.tools_config import get_tts_tools_config  # noqa: E402


def main() -> int:
    cfg = get_tts_tools_config()
    print("=== TTS 設定 ===")
    print(f"provider        : {cfg.provider}")
    print(f"voiceId         : {cfg.voice_id}")
    print(f"mock.duration   : {cfg.mock.default_duration}s\n")

    tts = MockTTSAdapter(settings.ffmpeg_bin, cfg.mock.default_duration)
    out_dir = settings.data_path / "voices" / "test" / "0"
    passed = total = 0

    # 1) health_check
    total += 1
    if tts.health_check():
        print("[OK]   health_check = True")
        passed += 1
    else:
        print("[FAIL] health_check = False")

    # 2) 有文字 → wav 存在、長度 > 0
    total += 1
    p1 = out_dir / "narr.wav"
    r1 = tts.synthesize("夜色深沉，少年握緊拳頭走向城門。", cfg.voice_id, p1)
    d1 = tts.get_audio_duration(p1)
    if p1.exists() and d1 > 0:
        print(f"[OK]   旁白 wav：{p1} (dur={d1:.2f}s, 回報={r1.duration:.2f}s)")
        passed += 1
    else:
        print(f"[FAIL] 旁白 wav 產生失敗：{p1}")

    # 3) 空白文字 → 使用 defaultDurationSeconds
    total += 1
    p2 = out_dir / "empty.wav"
    r2 = tts.synthesize("", cfg.voice_id, p2)
    if p2.exists() and abs(r2.duration - cfg.mock.default_duration) < 0.05:
        print(f"[OK]   空白旁白使用預設長度 {r2.duration:.2f}s")
        passed += 1
    else:
        print(
            f"[FAIL] 空白旁白長度 {r2.duration:.2f}s != 預設 "
            f"{cfg.mock.default_duration}s"
        )

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
