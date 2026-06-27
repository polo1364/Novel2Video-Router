"""背景任務執行器（MVP 用 threading）。

之後可替換為 Celery / RQ，介面維持 start_full_pipeline / start_stage。
"""
from __future__ import annotations

import threading

from ..services import orchestrator

# 記錄進行中的專案，避免重複觸發
_running: set[int] = set()
_lock = threading.Lock()


def is_running(project_id: int) -> bool:
    with _lock:
        return project_id in _running


def _wrap(project_id: int, target, *args):
    def runner():
        try:
            target(project_id, *args)
        finally:
            with _lock:
                _running.discard(project_id)

    return runner


def start_full_pipeline(project_id: int) -> bool:
    with _lock:
        if project_id in _running:
            return False
        _running.add(project_id)
    threading.Thread(
        target=_wrap(project_id, orchestrator.run_full_pipeline),
        daemon=True,
    ).start()
    return True


def start_stage(project_id: int, stage: str) -> bool:
    with _lock:
        if project_id in _running:
            return False
        _running.add(project_id)
    threading.Thread(
        target=_wrap(project_id, orchestrator.run_single_stage, stage),
        daemon=True,
    ).start()
    return True
