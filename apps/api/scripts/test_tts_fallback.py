"""驗證真實 TTS 失敗時的 fallback 行為（指向不存在的服務以保證觸發）。

驗證：
1. 連線失敗 → isFallback=True、status=fallback、仍產出可用 wav
2. 空白文字 → fallback 靜音（splitCount=0）
3. 長旁白（>120 字）→ 切段（splitCount>1，記錄於 meta），且仍產出 wav

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_tts_fallback.py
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
from app.config import settings  # noqa: E402
from app.tools_config import CosyVoiceConfig  # noqa: E402


def main() -> int:
    # 指向幾乎不可能有服務的埠，確保一定走 fallback
    bad = CosyVoiceConfig(base_url="http://127.0.0.1:59599", fallback_provider="mock")
    adapter = CosyVoiceAdapter(bad)
    out_dir = settings.data_path / "voices" / "test_fallback" / "0"
    passed = total = 0

    # 1) 一般文字 → fallback
    total += 1
    r1 = adapter.synthesize("夜色深沉，少年走向城門。", "narrator", out_dir / "a.wav")
    d1 = adapter.get_audio_duration(r1.path)
    if r1.path.exists() and d1 > 0 and r1.meta.get("isFallback") and r1.meta.get("status") == "fallback":
        print(f"[OK]   連線失敗→fallback：dur={d1:.2f}s error={r1.meta.get('error')[:40]}")
        passed += 1
    else:
        print(f"[FAIL] 連線失敗未正確 fallback：{r1.meta}")

    # 2) 空白文字 → fallback、splitCount=0
    total += 1
    r2 = adapter.synthesize("   ", "narrator", out_dir / "b.wav")
    if r2.path.exists() and r2.meta.get("isFallback") and r2.meta.get("splitCount") == 0:
        print(f"[OK]   空白文字→fallback 靜音 dur={r2.duration:.2f}s splitCount=0")
        passed += 1
    else:
        print(f"[FAIL] 空白文字處理異常：{r2.meta}")

    # 3) 長旁白 → 切段（splitCount>1）
    total += 1
    long_text = "。".join([f"這是第{i}段測試旁白，描述主角在山谷之中緩緩前行的情景" for i in range(8)]) + "。"
    r3 = adapter.synthesize(long_text, "narrator", out_dir / "c.wav")
    if r3.path.exists() and r3.meta.get("splitCount", 0) > 1:
        print(f"[OK]   長旁白切段：textLen={r3.meta['textLength']} splitCount={r3.meta['splitCount']}")
        passed += 1
    else:
        print(f"[FAIL] 長旁白未切段：{r3.meta}")

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
