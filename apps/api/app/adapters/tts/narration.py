"""Narration Normalizer：送入 TTS / 字幕前的旁白正規化。

在 text_normalize 之上提供結構化結果（原文 / 正規化後 / 是否變動 / 警告），
供 audio_manifest 記錄與排錯使用。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .text_normalize import normalize_text, split_for_tts


@dataclass
class NarrationResult:
    original: str
    final: str
    normalized: bool
    warnings: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.final.strip()


def normalize_narration(text: str) -> NarrationResult:
    """清理旁白：移除 Markdown、收斂空白、統一中文標點、移除重複標點。

    空白旁白安全 fallback：回傳 final="" 並附 warning，由上層改用靜音。
    """
    original = text or ""
    final = normalize_text(original)
    warnings: list[str] = []
    normalized = final != original.strip()
    if not final.strip():
        warnings.append("空白旁白：將以靜音 fallback")
    elif len(final) > 120:
        # 僅作提示；實際切段由 TTS adapter 的 split_for_tts 處理
        warnings.append(f"長旁白（{len(final)} 字）：合成時會自動切段")
    return NarrationResult(
        original=original, final=final, normalized=normalized, warnings=warnings
    )


def narration_segments(text: str, max_chars: int = 120) -> list[str]:
    """回傳長旁白切段結果（共用 text_normalize.split_for_tts）。"""
    return split_for_tts(normalize_text(text), max_chars)
