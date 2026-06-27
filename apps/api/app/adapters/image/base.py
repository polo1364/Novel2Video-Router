from __future__ import annotations

import abc
from pathlib import Path

from ..base import ImageResult


class ImageAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def generate(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        """依提示詞生成圖片並存到 out_path。"""
        raise NotImplementedError
