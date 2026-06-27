"""送入真實 TTS 前的文字清理與長旁白切段（所有真實 provider 共用）。

- normalize_text：移除 Markdown、HTML、多餘空白，並修正常見中文標點。
- split_for_tts：依標點把長旁白切成多段（每段不超過 max_chars），
  讓 TTS 較穩定，之後再把多段 wav 合併回單一 shot。
"""
from __future__ import annotations

import re

# Markdown / HTML 清理規則
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_HTML_TAG = re.compile(r"<[^>]+>")
_MD_EMPHASIS = re.compile(r"(\*{1,3}|_{1,3}|~~|`+)")
_MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.MULTILINE)
_MD_QUOTE = re.compile(r"^\s{0,3}>\s?", re.MULTILINE)
_MD_LIST = re.compile(r"^\s{0,3}([-*+]|\d+\.)\s+", re.MULTILINE)
_MULTI_SPACE = re.compile(r"[ \t\u3000]+")
_MULTI_NEWLINE = re.compile(r"\n{2,}")
_MULTI_PUNCT = re.compile(r"([。！？，、；：…])\1{1,}")

# 句子切分標點（中英）
_SENT_SPLIT = re.compile(r"(?<=[。！？!?；;\n])")

# 半形 -> 全形（中文語境較自然）
_HALF_TO_FULL = {
    ",": "，",
    ".": "。",
    "!": "！",
    "?": "？",
    ";": "；",
    ":": "：",
}


def normalize_text(text: str) -> str:
    """清理旁白文字。回傳清理後字串（可能為空字串）。"""
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = _MD_IMAGE.sub("", t)
    t = _MD_LINK.sub(r"\1", t)
    t = _HTML_TAG.sub("", t)
    t = _MD_HEADING.sub("", t)
    t = _MD_QUOTE.sub("", t)
    t = _MD_LIST.sub("", t)
    t = _MD_EMPHASIS.sub("", t)

    # 中文標點修正：把夾在中文之間的半形標點轉成全形
    t = _fix_cjk_punct(t)
    # 收斂重複標點與空白
    t = _MULTI_PUNCT.sub(r"\1", t)
    t = _MULTI_SPACE.sub(" ", t)
    t = _MULTI_NEWLINE.sub("\n", t)
    return t.strip()


def _fix_cjk_punct(text: str) -> str:
    out: list[str] = []
    for i, ch in enumerate(text):
        if ch in _HALF_TO_FULL:
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            # 僅在前或後為中日韓字元時轉全形，避免破壞英數（如 3.14）
            if _is_cjk(prev) or _is_cjk(nxt):
                out.append(_HALF_TO_FULL[ch])
                continue
        out.append(ch)
    return "".join(out)


def _is_cjk(ch: str) -> bool:
    if not ch:
        return False
    o = ord(ch)
    return (
        0x4E00 <= o <= 0x9FFF
        or 0x3400 <= o <= 0x4DBF
        or 0x3000 <= o <= 0x303F  # CJK 標點
        or 0xFF00 <= o <= 0xFFEF  # 全形
    )


def split_for_tts(text: str, max_chars: int = 120) -> list[str]:
    """把長旁白切成多段，每段長度 <= max_chars。

    先依句末標點切句，再貪婪合併；單句超長則硬切。
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    raw = [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]
    chunks: list[str] = []
    cur = ""
    for sent in raw:
        # 單句本身超長：先沖出當前累積，再硬切這句
        if len(sent) > max_chars:
            if cur:
                chunks.append(cur)
                cur = ""
            for i in range(0, len(sent), max_chars):
                chunks.append(sent[i : i + max_chars])
            continue
        if len(cur) + len(sent) <= max_chars:
            cur += sent
        else:
            if cur:
                chunks.append(cur)
            cur = sent
    if cur:
        chunks.append(cur)
    return chunks
