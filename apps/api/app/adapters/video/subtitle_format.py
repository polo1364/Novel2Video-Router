"""Subtitle Formatter：把旁白排成字幕行。

規則：
- 每行最多 max_chars 個字（預設 22）。
- 每段最多 max_lines 行（預設 2），超出截斷並加省略號。
- 避免標點出現在行首（若下一行會以標點開頭，向左退一字）。
"""
from __future__ import annotations

import re

# 不可出現在行首的標點
_NO_LINE_START = set("。，、；：！？）」』】…％,.!?;:)]}％’”")
_WS = re.compile(r"\s+")


def format_subtitle_lines(
    text: str, max_chars: int = 22, max_lines: int = 2
) -> list[str]:
    text = _WS.sub(" ", (text or "").strip())
    if not text:
        return []

    lines: list[str] = []
    i, n = 0, len(text)
    while i < n:
        end = min(i + max_chars, n)
        # 若下一行起點是標點，往左退（避免標點置於行首），至少保留 1 字
        if end < n:
            while end > i + 1 and text[end] in _NO_LINE_START:
                end -= 1
        lines.append(text[i:end].strip())
        i = end

    if len(lines) > max_lines:
        kept = lines[:max_lines]
        last = kept[-1]
        if len(last) >= max_chars:
            last = last[: max_chars - 1]
        kept[-1] = last + "…"
        lines = kept
    return [ln for ln in lines if ln]
