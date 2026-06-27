"""Mock BGM adapter：第一版不啟用，get_bgm 直接回 None（無背景音樂）。"""
from __future__ import annotations

from pathlib import Path

from .base import BGMAdapter


class MockBGMAdapter(BGMAdapter):
    name = "mock"

    def health_check(self) -> bool:
        return True

    def get_bgm(self, mood: str, duration: float, out_path: Path) -> Path | None:
        # 第一版不啟用 BGM
        return None
