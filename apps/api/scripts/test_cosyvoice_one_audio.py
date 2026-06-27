"""CosyVoice 產生單段音訊（離線時自動 fallback mock）。

驗證：
1. synthesize 產出 wav（檔案存在、ffprobe 取得長度 > 0）
2. meta 含 provider / isFallback / textLength / splitCount / sampleRate
3. CosyVoice 啟動 → 真實 wav；未啟動 → fallback 靜音（兩者都算通過）

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_cosyvoice_one_audio.py
    .\\.venv\\Scripts\\python.exe scripts\\test_cosyvoice_one_audio.py "要合成的旁白文字"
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
from app.tools_config import get_tts_tools_config  # noqa: E402


def main() -> int:
    text = sys.argv[1] if len(sys.argv) > 1 else "夜色深沉，少年握緊拳頭，走向未知的城門。"
    c = get_tts_tools_config().cosyvoice
    adapter = CosyVoiceAdapter(c)
    out = settings.voice_output(0, 0, 0)  # data/voices/0/0/0.wav (測試用)

    print(f"baseUrl : {c.base_url}")
    print(f"text    : {text}\n生成中 ...")
    res = adapter.synthesize(text, c.voice_id, out)
    dur = adapter.get_audio_duration(res.path)

    passed = total = 0
    total += 1
    if res.path.exists() and dur > 0:
        tag = "FALLBACK(mock 靜音)" if res.meta.get("isFallback") else "REAL(CosyVoice)"
        print(f"[OK]   [{tag}] {res.path} (dur={dur:.2f}s)")
        passed += 1
    else:
        print(f"[FAIL] 未產出有效音訊：{res.path}")

    total += 1
    keys = ("provider", "isFallback", "textLength", "splitCount", "sampleRate", "status")
    if all(k in res.meta for k in keys):
        print(
            f"[OK]   meta：provider={res.meta['provider']} "
            f"isFallback={res.meta['isFallback']} textLen={res.meta['textLength']} "
            f"split={res.meta['splitCount']} sr={res.meta['sampleRate']} "
            f"status={res.meta['status']}"
        )
        passed += 1
    else:
        print(f"[FAIL] meta 欄位不齊：{res.meta}")

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
