"""Local BGM adapter（stub，第二階段實作）。

規劃：從本地素材庫 / 本地音樂生成模型挑選或生成符合 mood 的 BGM。

TODO(stage2):
  1. 建立本地 BGM 素材庫（依 mood / tempo 分類）或接本地音樂生成。
  2. 依 duration 裁切 / 循環，輸出統一格式 wav 到 out_path。
  3. 與 Video Composer 的 ducking（旁白時壓低 BGM）整合。
"""
from __future__ import annotations

from pathlib import Path

from .base import BGMAdapter


class LocalBGMAdapter(BGMAdapter):
    name = "local"

    def __init__(self, library_path: str = ""):
        self.library_path = library_path

    def health_check(self) -> bool:
        return bool(self.library_path) and Path(self.library_path).exists()

    def get_bgm(self, mood: str, duration: float, out_path: Path) -> Path | None:
        raise NotImplementedError(
            "LocalBGMAdapter 尚未實作（第二階段）。第一版不啟用 BGM。"
        )
