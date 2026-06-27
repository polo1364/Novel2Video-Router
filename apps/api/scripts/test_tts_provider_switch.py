"""驗證 TTS provider 可透過設定切換，且全部走同一介面。

驗證：
1. 每個 provider 的 adapter 都能建立且 name 正確
2. 全部為 TTSAdapter 子類（pipeline 只依賴介面）
3. factory.get_tts_adapter() 回傳的 adapter 對應目前設定的 defaultProvider

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_tts_provider_switch.py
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

from app.adapters.factory import get_tts_adapter  # noqa: E402
from app.adapters.tts.base import TTSAdapter  # noqa: E402
from app.adapters.tts.chattts import ChatTTSAdapter  # noqa: E402
from app.adapters.tts.cosyvoice import CosyVoiceAdapter  # noqa: E402
from app.adapters.tts.gpt_sovits import GptSoVitsAdapter  # noqa: E402
from app.adapters.tts.mock import MockTTSAdapter  # noqa: E402
from app.tools_config import get_tts_tools_config  # noqa: E402


def main() -> int:
    cfg = get_tts_tools_config()
    adapters = {
        "mock": MockTTSAdapter(),
        "cosyvoice": CosyVoiceAdapter(cfg.cosyvoice),
        "gpt_sovits": GptSoVitsAdapter(cfg.gpt_sovits),
        "chattts": ChatTTSAdapter(cfg.chattts),
    }

    passed = total = 0
    for name, ad in adapters.items():
        total += 1
        ok = ad.name == name and isinstance(ad, TTSAdapter)
        print(f"[{'OK' if ok else 'FAIL'}]   {name} -> {type(ad).__name__} (name={ad.name})")
        passed += 1 if ok else 0

    total += 1
    active = get_tts_adapter()
    if active.name == cfg.provider:
        print(f"[OK]   get_tts_adapter() = {type(active).__name__}（對應 defaultProvider={cfg.provider}）")
        passed += 1
    else:
        print(f"[FAIL] get_tts_adapter()={active.name} 與 defaultProvider={cfg.provider} 不符")

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
