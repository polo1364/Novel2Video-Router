"""CosyVoice 連線檢查。

顯示設定並對 baseUrl 做 health_check。未啟動時會 FAIL（屬正常，
實際合成會自動 fallback 到 mock）。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_cosyvoice_health.py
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

from app.adapters.tts.cosyvoice import CosyVoiceAdapter  # noqa: E402
from app.tools_config import get_tts_tools_config  # noqa: E402


def main() -> int:
    cfg = get_tts_tools_config()
    c = cfg.cosyvoice
    print("=== CosyVoice 設定 ===")
    print(f"defaultProvider  : {cfg.provider}")
    print(f"baseUrl          : {c.base_url}")
    print(f"voiceId          : {c.voice_id}")
    print(f"language         : {c.language}")
    print(f"speed/sampleRate : {c.speed} / {c.sample_rate}")
    print(f"fallbackProvider : {c.fallback_provider}\n")

    adapter = CosyVoiceAdapter(c)
    if adapter.health_check():
        print(f"[OK]   CosyVoice 連線成功：{c.base_url}")
        return 0
    print(
        f"[FAIL] 無法連線 CosyVoice：{c.base_url}\n"
        "       未啟動屬正常，合成時會自動 fallback 到 mock 靜音。"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
