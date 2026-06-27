"""Subtitle Formatter 測試。

驗證：每行 <= 22 字、最多 2 行、標點不置於行首、超長截斷加省略號。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_subtitle_formatter.py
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

from app.adapters.video.subtitle_format import (  # noqa: E402
    _NO_LINE_START,
    format_subtitle_lines,
)

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -> {detail}" if detail else ""))


def main() -> int:
    max_chars, max_lines = 22, 2

    # 短句單行
    lines = format_subtitle_lines("夜色深沉，少年前行。", max_chars, max_lines)
    check(len(lines) == 1, "短句單行", str(lines))

    # 每行長度限制
    text = "一二三四五六七八九十" * 3  # 30 字
    lines = format_subtitle_lines(text, max_chars, max_lines)
    check(all(len(ln) <= max_chars for ln in lines), "每行不超過 22 字",
          str([len(ln) for ln in lines]))

    # 最多 2 行
    check(len(lines) <= max_lines, "最多 2 行", f"{len(lines)} 行")

    # 標點不置首：構造會讓標點落在第 23 字的情況
    text2 = "一二三四五六七八九十一二三四五六七八九十一，二三四"
    lines2 = format_subtitle_lines(text2, max_chars, max_lines)
    no_lead = all(not ln or ln[0] not in _NO_LINE_START for ln in lines2)
    check(no_lead, "標點不出現在行首", str(lines2))

    # 超長截斷加省略號
    long_text = "字" * 100
    lines3 = format_subtitle_lines(long_text, max_chars, max_lines)
    check(len(lines3) == max_lines and lines3[-1].endswith("…"),
          "超長截斷加省略號", str(lines3))
    check(all(len(ln) <= max_chars for ln in lines3), "截斷後仍不超長",
          str([len(ln) for ln in lines3]))

    # 空字串
    check(format_subtitle_lines("", max_chars, max_lines) == [], "空字串回空", "")

    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
