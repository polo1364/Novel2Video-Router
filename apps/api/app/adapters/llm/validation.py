"""LLM 產出的輕量 schema 驗證。

每個欄位定義 (預設值, 是否必填)。缺欄位或空值時：
- 補上預設值
- 必填欄位會記錄一筆 warning
不會拋例外，確保 pipeline 不中斷。
"""
from __future__ import annotations

import logging
from typing import Any, Callable

# spec: field -> (default, required)
CHARACTER_SPEC: dict[str, tuple[Any, bool]] = {
    "name": ("", True),
    "aliases": (list, False),
    "description": ("", False),
    "appearance": ("", False),
}

WORLD_SPEC: dict[str, tuple[Any, bool]] = {
    "category": ("setting", False),
    "name": ("", True),
    "description": ("", False),
}

SHOT_SPEC: dict[str, tuple[Any, bool]] = {
    "shot_description": ("", False),
    "image_prompt": ("", True),
    "narration_text": ("", True),
    "duration": (4.0, False),
}


def _default(value: Any) -> Any:
    return value() if isinstance(value, Callable) else value


def coerce_item(
    item: dict,
    spec: dict[str, tuple[Any, bool]],
    task: str,
    logger: logging.Logger,
    idx: int = 0,
) -> dict:
    out: dict[str, Any] = {}
    if not isinstance(item, dict):
        logger.warning("[validate:%s] 第 %s 筆不是物件，已忽略內容", task, idx)
        item = {}
    for field, (default, required) in spec.items():
        val = item.get(field)
        missing = val is None or (isinstance(val, str) and val.strip() == "")
        if missing:
            if required:
                logger.warning(
                    "[validate:%s] 第 %s 筆缺少必填欄位 '%s'，補預設值",
                    task,
                    idx,
                    field,
                )
            out[field] = _default(default)
        else:
            out[field] = val
    return out


def coerce_duration(value: Any, default: float = 4.0) -> float:
    try:
        d = float(value)
        return d if d > 0 else default
    except (TypeError, ValueError):
        return default
