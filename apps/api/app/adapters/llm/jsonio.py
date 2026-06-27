"""LLM 輸出的 JSON 解析工具：容忍 <think> 標記、markdown code fence 與多餘文字。"""
from __future__ import annotations

import json
import re
from typing import Any

# 推理型模型（如 deepseek-r1）會輸出 <think>...</think>，需先移除
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def clean_text(text: str) -> str:
    text = _THINK_RE.sub("", text or "")
    return text.strip()


def extract_json(text: str) -> Any:
    """嘗試從 LLM 輸出解析出 JSON（array 或 object）。失敗時拋出 ValueError。"""
    cleaned = clean_text(text)
    if not cleaned:
        raise ValueError("空白輸出，無法解析 JSON")

    candidates: list[str] = []
    fence = _FENCE_RE.search(cleaned)
    if fence:
        candidates.append(fence.group(1).strip())
    candidates.append(cleaned)

    for cand in candidates:
        # 1) 直接整段解析
        try:
            return json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            pass
        # 2) 擷取第一個平衡的 [] 或 {} 區塊
        snippet = _balanced_block(cand)
        if snippet is not None:
            try:
                return json.loads(snippet)
            except (json.JSONDecodeError, ValueError):
                pass

    raise ValueError("無法從輸出解析合法 JSON")


def _balanced_block(text: str) -> str | None:
    """找出第一個成對的 [] 或 {} 區塊（考慮字串內的括號與跳脫）。"""
    start = -1
    for i, ch in enumerate(text):
        if ch in "[{":
            start = i
            break
    if start == -1:
        return None

    depth = 0
    in_str = False
    esc = False
    for j in range(start, len(text)):
        ch = text[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
            if depth == 0:
                return text[start : j + 1]
    return None
