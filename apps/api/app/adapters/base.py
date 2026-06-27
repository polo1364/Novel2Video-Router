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
class ImageRequest:
    """單一鏡頭的生圖請求。"""

    positive_prompt: str
    out_path: Path
    negative_prompt: str = ""
    seed: int = 0
    width: int = 1280
    height: int = 720
    project_id: int | None = None
    chapter_id: int | None = None
    shot_id: int | None = None


@dataclass
class ImageResult:
    path: Path
    width: int
    height: int
    meta: dict = field(default_factory=dict)


@dataclass
class TTSRequest:
    """單一鏡頭的配音請求。"""

    text: str
    out_path: Path
    voice_id: str = "narrator"
    project_id: int | None = None
    chapter_id: int | None = None
    shot_id: int | None = None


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
