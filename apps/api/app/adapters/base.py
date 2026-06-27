"""Adapter 共用的資料結構。"""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class CharacterDraft:
    name: str
    aliases: list[str] = field(default_factory=list)
    description: str = ""
    appearance: str = ""


@dataclass
class WorldDraft:
    category: str
    name: str
    description: str = ""


@dataclass
class ShotDraft:
    shot_description: str
    image_prompt: str
    narration_text: str
    duration: float = 4.0


@dataclass
class ImageResult:
    path: Path
    width: int
    height: int
    meta: dict = field(default_factory=dict)


@dataclass
class AudioResult:
    path: Path
    duration: float
    meta: dict = field(default_factory=dict)


@dataclass
class ComposeShot:
    """影片合成所需的單一鏡頭素材。"""

    image_path: Path
    audio_path: Path | None
    duration: float
    subtitle: str = ""


@dataclass
class VideoResult:
    path: Path
    duration: float
    resolution: str
