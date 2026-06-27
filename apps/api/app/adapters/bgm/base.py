"""背景音樂（BGM）adapter 抽象介面（預留，第一版不啟用）。

介面：
- health_check() -> bool
- get_bgm(mood, duration, out_path) -> Path | None
"""
from __future__ import annotations

import abc
from pathlib import Path


class BGMAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def health_check(self) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def get_bgm(self, mood: str, duration: float, out_path: Path) -> Path | None:
        """取得一段約 duration 秒、符合 mood 的 BGM；無則回 None。"""
        raise NotImplementedError
