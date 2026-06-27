"""每個專案一份記錄檔，同時輸出到 console。

- get_project_logger：pipeline 主記錄（data/logs/{projectId}.log）
- get_image_logger：生圖記錄（data/logs/{projectId}/image_generation.log）
"""
from __future__ import annotations

import logging
from pathlib import Path

from .config import settings

_FILE_FMT = logging.Formatter(
    "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)
_CONSOLE_FMT = logging.Formatter("[%(name)s] %(levelname)s %(message)s")


def _build_logger(
    logger_name: str, log_path: Path, console: bool = True
) -> logging.Logger:
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    log_path.parent.mkdir(parents=True, exist_ok=True)
    target = str(log_path)

    has_file = any(
        getattr(h, "_n2v_path", None) == target for h in logger.handlers
    )
    if not has_file:
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(_FILE_FMT)
        fh._n2v_path = target  # type: ignore[attr-defined]
        logger.addHandler(fh)

    if console:
        has_console = any(
            getattr(h, "_n2v_console", False) for h in logger.handlers
        )
        if not has_console:
            sh = logging.StreamHandler()
            sh.setFormatter(_CONSOLE_FMT)
            sh._n2v_console = True  # type: ignore[attr-defined]
            logger.addHandler(sh)

    return logger


def get_project_logger(project_id: int) -> logging.Logger:
    """專案主記錄 logger（重複呼叫不會重覆掛 handler）。"""
    return _build_logger(f"project.{project_id}", settings.project_log(project_id))


def get_image_logger(project_id: int) -> logging.Logger:
    """生圖專用 logger，寫到 data/logs/{projectId}/image_generation.log。"""
    return _build_logger(
        f"image.{project_id}", settings.image_log(project_id), console=False
    )


def get_tts_logger(project_id: int) -> logging.Logger:
    """配音專用 logger，寫到 data/logs/{projectId}/tts_generation.log。"""
    return _build_logger(
        f"tts.{project_id}", settings.tts_log(project_id), console=False
    )


def get_audio_quality_logger(project_id: int) -> logging.Logger:
    """音訊品質專用 logger，寫到 data/logs/{projectId}/audio_quality.log。"""
    return _build_logger(
        f"audioq.{project_id}", settings.audio_quality_log(project_id), console=False
    )
