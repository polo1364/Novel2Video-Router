from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# === Project ===
class ProjectCreate(BaseModel):
    name: str
    description: str = ""


class ProjectOut(ORMModel):
    id: int
    name: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime


class ProjectStats(ProjectOut):
    chapter_count: int = 0
    scene_count: int = 0
    shot_count: int = 0
    character_count: int = 0
    has_novel: bool = False
    has_video: bool = False


# === Novel ===
class NovelOut(ORMModel):
    id: int
    project_id: int
    filename: str
    format: str
    char_count: int


# === Chapter / Scene / Shot ===
class ShotOut(ORMModel):
    id: int
    scene_id: int
    index: int
    shot_description: str
    image_prompt: str
    narration_text: str
    duration: float


class SceneOut(ORMModel):
    id: int
    chapter_id: int
    index: int
    summary: str
    content: str


class ChapterOut(ORMModel):
    id: int
    project_id: int
    novel_id: int
    index: int
    title: str


# === Character / World ===
class CharacterOut(ORMModel):
    id: int
    project_id: int
    name: str
    aliases: list
    description: str
    appearance: str
    first_scene_id: int | None


class WorldSettingOut(ORMModel):
    id: int
    project_id: int
    category: str
    name: str
    description: str


# === Asset / Video ===
class AssetOut(ORMModel):
    id: int
    project_id: int
    shot_id: int | None
    type: str
    status: str
    adapter: str
    meta: dict


class VideoOut(ORMModel):
    id: int
    project_id: int
    label: str = "final"
    status: str
    duration: float
    resolution: str


# === Job / Pipeline 進度 ===
class JobOut(ORMModel):
    id: int
    project_id: int
    stage: str
    status: str
    progress: int
    message: str
    error: str


class PipelineStatus(BaseModel):
    project_id: int
    project_status: str
    overall_progress: int
    current_stage: str | None
    stages: list[JobOut]
