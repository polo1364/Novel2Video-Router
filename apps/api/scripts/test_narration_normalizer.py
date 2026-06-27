"""Narration Normalizer 測試。

驗證：移除 Markdown、收斂空白、統一中文標點、移除重複標點、空白 fallback、長句切段。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_narration_normalizer.py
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

from app.adapters.tts.narration import (  # noqa: E402
    narration_segments,
    normalize_narration,
)

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -> {detail}" if detail else ""))


def main() -> int:
    # Markdown 移除
    r = normalize_narration("# 標題\n**林動**走進了 [城門](http://x) 之中")
    check("林動走進了 城門 之中" in r.final or "城門" in r.final and "#" not in r.final and "*" not in r.final,
          "移除 Markdown / 連結", r.final)

    # 多餘空白
    r = normalize_narration("夜色    深沉\n\n\n少年   前行")
    check("  " not in r.final and "\n\n" not in r.final, "收斂多餘空白", repr(r.final))

    # 中文標點統一（半形→全形）
    r = normalize_narration("他說,世界,真大.")
    check("，" in r.final and "。" in r.final, "中文標點統一", r.final)

    # 重複標點移除
    r = normalize_narration("真的嗎？？？！！")
    check(r.final.count("？") == 1 and r.final.count("！") == 1, "移除重複標點", r.final)

    # 空白 fallback
    r = normalize_narration("   \n  ")
    check(r.is_empty and r.warnings, "空白旁白安全 fallback", str(r.warnings))

    # 長句切段
    long_text = "。".join([f"這是第{i}段描述主角在山谷中緩緩前行的旁白內容" for i in range(10)]) + "。"
    segs = narration_segments(long_text, 120)
    check(len(segs) > 1 and all(len(s) <= 120 for s in segs),
          "長句自動切段", f"{len(segs)} 段，最長 {max(len(s) for s in segs)} 字")

    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
