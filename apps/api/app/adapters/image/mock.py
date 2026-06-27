"""Mock 生圖 adapter：用 Pillow 畫帶提示詞文字的佔位圖。"""
from __future__ import annotations

import hashlib
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..base import ImageRequest, ImageResult
from .base import ImageAdapter

# Windows 常見中文字型，依序嘗試
_FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msjh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _color_from(text: str) -> tuple[int, int, int]:
    h = hashlib.md5(text.encode("utf-8")).hexdigest()
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class MockImageAdapter(ImageAdapter):
    name = "mock"

    def health_check(self) -> bool:
        return True

    def generate_image(self, req: ImageRequest) -> ImageResult:
        return self._draw(
            req.positive_prompt, req.out_path, req.width, req.height
        )

    def _draw(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        out_path.parent.mkdir(parents=True, exist_ok=True)

        base = _color_from(prompt)
        img = Image.new("RGB", (width, height), base)
        draw = ImageDraw.Draw(img)

        # 垂直漸層讓畫面不死板
        for y in range(height):
            ratio = y / max(height, 1)
            shade = tuple(int(c * (0.55 + 0.45 * ratio)) for c in base)
            draw.line([(0, y), (width, y)], fill=shade)

        title_font = _load_font(max(20, width // 30))
        body_font = _load_font(max(16, width // 45))

        draw.text((30, 24), "[MOCK IMAGE]", font=title_font, fill=(255, 255, 255))

        wrapped = textwrap.fill(prompt, width=max(20, width // 22))
        draw.multiline_text(
            (30, height // 2 - 60),
            wrapped,
            font=body_font,
            fill=(255, 255, 255),
            spacing=8,
        )
        draw.text(
            (30, height - 50),
            f"{width}x{height}",
            font=body_font,
            fill=(230, 230, 230),
        )

        img.save(out_path, "PNG")
        return ImageResult(
            path=out_path,
            width=width,
            height=height,
            meta={"prompt": prompt, "adapter": self.name},
        )
