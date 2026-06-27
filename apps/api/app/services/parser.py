"""規則式拆章 / 拆場景（不需 LLM）。"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 章節標題：第X章/回/節/卷（支援中文數字與阿拉伯數字）
_CHAPTER_RE = re.compile(
    r"^\s*(第\s*[0-9零一二三四五六七八九十百千兩两]+\s*[章回節节卷][^\n]*)$",
    re.MULTILINE,
)
# Markdown 標題
_MD_HEADING_RE = re.compile(r"^#{1,6}\s+([^\n]+)$", re.MULTILINE)
# 場景分隔符
_SCENE_SEP_RE = re.compile(r"\n\s*(?:[-*=＊※◇□☆★]{3,}|[-*=]{3,})\s*\n")

FALLBACK_CHAPTER_CHARS = 3000
MAX_SCENE_CHARS = 600
MIN_SCENE_CHARS = 80


@dataclass
class ParsedChapter:
    title: str
    content: str


@dataclass
class ParsedScene:
    summary: str
    content: str


def split_chapters(text: str, fmt: str = "txt") -> list[ParsedChapter]:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []

    matches = _heading_matches(text, fmt)
    if matches:
        return _split_by_matches(text, matches)
    return _split_by_size(text, FALLBACK_CHAPTER_CHARS)


def _heading_matches(text: str, fmt: str) -> list[re.Match]:
    if fmt == "md":
        md = list(_MD_HEADING_RE.finditer(text))
        if md:
            return md
    return list(_CHAPTER_RE.finditer(text))


def _split_by_matches(text: str, matches: list[re.Match]) -> list[ParsedChapter]:
    chapters: list[ParsedChapter] = []
    # 第一個標題前的序文（若有實質內容）
    preface = text[: matches[0].start()].strip()
    if len(preface) >= MIN_SCENE_CHARS:
        chapters.append(ParsedChapter(title="序", content=preface))

    for i, m in enumerate(matches):
        title = m.group(1).strip().lstrip("# ").strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()
        chapters.append(ParsedChapter(title=title or f"第{i + 1}章", content=content))
    return chapters


def _split_by_size(text: str, size: int) -> list[ParsedChapter]:
    paras = [p for p in text.split("\n\n") if p.strip()]
    chapters: list[ParsedChapter] = []
    buf: list[str] = []
    length = 0
    for p in paras:
        buf.append(p)
        length += len(p)
        if length >= size:
            idx = len(chapters) + 1
            chapters.append(
                ParsedChapter(title=f"第{idx}章", content="\n\n".join(buf).strip())
            )
            buf, length = [], 0
    if buf:
        idx = len(chapters) + 1
        chapters.append(
            ParsedChapter(title=f"第{idx}章", content="\n\n".join(buf).strip())
        )
    return chapters


def split_scenes(chapter_content: str) -> list[ParsedScene]:
    content = (chapter_content or "").strip()
    if not content:
        return []

    blocks = _SCENE_SEP_RE.split(content)
    scenes: list[ParsedScene] = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        scenes.extend(_chunk_block(block))

    if not scenes:
        scenes.append(ParsedScene(summary=_summary(content), content=content))
    return scenes


def _chunk_block(block: str) -> list[ParsedScene]:
    """以段落為單位，依字數上限聚合成場景。"""
    paras = [p.strip() for p in block.split("\n") if p.strip()]
    scenes: list[ParsedScene] = []
    buf: list[str] = []
    length = 0
    for p in paras:
        buf.append(p)
        length += len(p)
        if length >= MAX_SCENE_CHARS:
            text = "\n".join(buf).strip()
            scenes.append(ParsedScene(summary=_summary(text), content=text))
            buf, length = [], 0
    if buf:
        text = "\n".join(buf).strip()
        # 過短就併入上一個場景
        if scenes and length < MIN_SCENE_CHARS:
            prev = scenes[-1]
            merged = f"{prev.content}\n{text}".strip()
            scenes[-1] = ParsedScene(summary=_summary(merged), content=merged)
        else:
            scenes.append(ParsedScene(summary=_summary(text), content=text))
    return scenes


def _summary(text: str, limit: int = 40) -> str:
    first = re.split(r"[。！？\n]", text.strip(), maxsplit=1)[0]
    return (first[:limit]).strip()
