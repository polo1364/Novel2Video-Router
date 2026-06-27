"""Mock LLM adapter：以規則啟發式產生角色 / 世界觀 / 分鏡，不需任何模型。"""
from __future__ import annotations

import re
from collections import Counter

from ..base import CharacterDraft, ShotDraft, WorldDraft
from .base import LLMAdapter

# 對話動詞：名字常出現在這些字之前，用來猜測角色名
_SPEAK_VERBS = "說道問喊叫笑罵嘆想答應喝吼"
_NAME_RE = re.compile(rf"([\u4e00-\u9fa5]{{2,4}})[{_SPEAK_VERBS}]")
# 世界觀名詞後綴
_WORLD_SUFFIX = {
    "城": "place",
    "國": "place",
    "山": "place",
    "門": "organization",
    "派": "organization",
    "宗": "organization",
    "殿": "place",
    "界": "setting",
    "族": "organization",
}
_WORLD_RE = re.compile(
    rf"([\u4e00-\u9fa5]{{1,4}}[{''.join(_WORLD_SUFFIX.keys())}])"
)
_SENT_SPLIT_RE = re.compile(r"[。！？\n]")


class MockLLMAdapter(LLMAdapter):
    name = "mock"

    def generate_text(self, prompt: str, system: str = "") -> str:
        return f"[mock-llm] {prompt[:80]}"

    def generate_json(self, prompt, schema=None, system: str = "", task: str = "generate"):
        # mock 以規則覆寫 domain 方法，generate_json 僅回傳空物件
        return {}

    def health_check(self) -> bool:
        return True

    def generate_image_prompt(self, description: str) -> str:
        return f"cinematic, illustration, detailed, scene: {description[:60]}"

    def extract_characters(self, text: str) -> list[CharacterDraft]:
        counts = Counter(m.group(1) for m in _NAME_RE.finditer(text))
        # 過濾過於常見的非角色詞
        stop = {"他們", "我們", "你們", "大家", "眾人"}
        names = [(n, c) for n, c in counts.most_common(20) if n not in stop]
        names = names[:6]
        return [
            CharacterDraft(
                name=name,
                aliases=[],
                description=f"在文中出現約 {cnt} 次的角色（mock 推測）。",
                appearance="（mock 佔位：外貌待真實 LLM 生成）",
            )
            for name, cnt in names
        ]

    def extract_world(self, text: str) -> list[WorldDraft]:
        seen: dict[str, WorldDraft] = {}
        for m in _WORLD_RE.finditer(text):
            term = m.group(1)
            if term in seen:
                continue
            suffix = term[-1]
            seen[term] = WorldDraft(
                category=_WORLD_SUFFIX.get(suffix, "setting"),
                name=term,
                description="（mock 佔位：設定描述待真實 LLM 生成）",
            )
            if len(seen) >= 10:
                break
        return list(seen.values())

    def generate_storyboard(self, scene_text: str) -> list[ShotDraft]:
        sentences = [
            s.strip() for s in _SENT_SPLIT_RE.split(scene_text) if s.strip()
        ]
        if not sentences:
            sentences = ["（空場景）"]
        # 每 1-2 句合併成一個鏡頭，最多 4 個鏡頭
        shots: list[ShotDraft] = []
        chunk: list[str] = []
        for sent in sentences:
            chunk.append(sent)
            if len(chunk) >= 2:
                shots.append(self._make_shot(chunk))
                chunk = []
            if len(shots) >= 4:
                break
        if chunk and len(shots) < 4:
            shots.append(self._make_shot(chunk))
        if not shots:
            shots.append(self._make_shot(["（空場景）"]))
        return shots

    @staticmethod
    def _make_shot(sentences: list[str]) -> ShotDraft:
        narration = "，".join(sentences)
        # 估算時長：中文約每秒 4 字，最少 2 秒
        duration = max(2.0, round(len(narration) / 4.0, 1))
        prompt = (
            "cinematic, illustration, detailed, "
            f"scene: {narration[:60]}"
        )
        return ShotDraft(
            shot_description=narration[:80],
            image_prompt=prompt,
            narration_text=narration,
            duration=duration,
        )
