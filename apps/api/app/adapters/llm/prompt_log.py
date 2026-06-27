"""把每次 LLM 呼叫的 prompt / raw response / parsed JSON 落盤，方便排查。

路徑：data/logs/{projectId}/llm/{timestamp}_{task}.json
記錄本身絕不可讓 pipeline 崩潰，因此所有錯誤都吞掉。
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from ...config import settings

_SAFE_RE = re.compile(r"[^0-9A-Za-z_\-]+")
_counter = 0


def _safe(name: str) -> str:
    return _SAFE_RE.sub("_", name or "task")[:40]


def write(project_id: int, task: str, payload: dict[str, Any]) -> None:
    global _counter
    try:
        d = settings.llm_log_dir(project_id)
        d.mkdir(parents=True, exist_ok=True)
        _counter = (_counter + 1) % 100000
        ts = time.strftime("%Y%m%d_%H%M%S")
        fname = f"{ts}_{_counter:05d}_{_safe(task)}.json"
        (d / fname).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:  # noqa: BLE001 - 記錄失敗不可影響主流程
        pass
