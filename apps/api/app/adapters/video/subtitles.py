"""用 Pillow 產生透明字幕疊圖（供 ffmpeg overlay，使字幕固定、不隨 Ken Burns 移動）。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for ch in text:
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + ch
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = ch
    if current:
        lines.append(current)
    return lines


def render_subtitle(
    text: str, width: int, height: int, out_path: Path
) -> Path | None:
    """產生一張 width x height 的透明 PNG，底部置中顯示字幕。無文字則回傳 None。"""
    text = (text or "").strip()
    if not text:
        return None

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = max(20, int(height * 0.045))
    font = _load_font(font_size)
    margin_x = int(width * 0.08)
    max_text_width = width - 2 * margin_x

    lines = _wrap(draw, text, font, max_text_width)
    # 最多顯示 3 行，過長截斷
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1][:-1] + "…"

    line_height = int(font_size * 1.35)
    block_height = line_height * len(lines)
    pad = int(font_size * 0.5)
    box_top = height - block_height - pad * 2 - int(height * 0.05)

    # 半透明底框
    draw.rectangle(
        [0, box_top, width, box_top + block_height + pad * 2],
        fill=(0, 0, 0, 140),
    )

    y = box_top + pad
    for line in lines:
        line_width = draw.textlength(line, font=font)
        x = (width - line_width) / 2
        # 描邊增加可讀性
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            draw.text((x + dx, y + dy), line, font=font, fill=(0, 0, 0, 220))
        draw.text((x, y), line, font=font, fill=(255, 255, 255, 255))
        y += line_height

    img.save(out_path, "PNG")
    return out_path
