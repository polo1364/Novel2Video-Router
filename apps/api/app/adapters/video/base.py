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
        """將多個鏡頭（圖片 + 旁白 + 字幕 + Ken Burns）合成為一支 MP4。"""
        raise NotImplementedError

    @abc.abstractmethod
    def concat_videos(
        self, video_paths: list[Path], out_path: Path
    ) -> VideoResult:
        """將多支影片（如各章）合併為一支 MP4。"""
        raise NotImplementedError
