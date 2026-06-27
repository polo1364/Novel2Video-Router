from __future__ import annotations

import abc
from pathlib import Path

from ..base import ComposeShot, VideoResult


class VideoAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def compose(
        self,
        shots: list[ComposeShot],
        out_path: Path,
        width: int,
        height: int,
        fps: int,
    ) -> VideoResult:
        """將多個鏡頭（圖片 + 音訊）合成為一支 MP4。"""
        raise NotImplementedError
