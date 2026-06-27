"""ComfyUI 生圖 adapter（stub）。

預留接本地 ComfyUI。MVP 未啟用。
真實串接流程：
1. 載入 workflow JSON 範本，填入 prompt / seed / 尺寸。
2. POST {base_url}/prompt 取得 prompt_id。
3. 輪詢 {base_url}/history/{prompt_id} 直到完成。
4. 從 {base_url}/view 下載輸出圖片存到 out_path。
"""
from __future__ import annotations

from pathlib import Path

from ..base import ImageResult
from .base import ImageAdapter


class ComfyUIAdapter(ImageAdapter):
    name = "comfyui"

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def generate(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        raise NotImplementedError(
            "ComfyUIAdapter 尚未實作（第二階段）。請將 IMAGE_ADAPTER 設為 mock。"
        )
