"""Pipeline 編排器：依序執行各階段，並透過 jobs 表回報進度。"""
from __future__ import annotations

import traceback
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..adapters.base import ComposeShot
from ..adapters.factory import (
    get_image_adapter,
    get_llm_adapter,
    get_tts_adapter,
    get_video_adapter,
)
from ..config import settings
from ..database import SessionLocal
from ..tools_config import get_tts_tools_config
from ..models import (
    Asset,
    Chapter,
    Character,
    Job,
    Novel,
    Project,
    Scene,
    Shot,
    Stage,
    Status,
    Video,
    WorldSetting,
)
from . import parser

# 抽取角色 / 世界觀時取樣的最大字數
SAMPLE_LIMIT = 8000


# === Job 進度工具 ===
def ensure_jobs(db: Session, project_id: int) -> None:
    existing = {
        j.stage for j in db.scalars(select(Job).where(Job.project_id == project_id))
    }
    for stage in Stage.ORDER:
        if stage not in existing:
            db.add(Job(project_id=project_id, stage=stage, status=Status.PENDING))
    db.commit()


def _job(db: Session, project_id: int, stage: str) -> Job:
    job = db.scalar(
        select(Job).where(Job.project_id == project_id, Job.stage == stage)
    )
    if job is None:
        job = Job(project_id=project_id, stage=stage)
        db.add(job)
        db.commit()
        db.refresh(job)
    return job


def _update(
    db: Session,
    project_id: int,
    stage: str,
    *,
    status: str | None = None,
    progress: int | None = None,
    message: str | None = None,
    error: str | None = None,
) -> None:
    job = _job(db, project_id, stage)
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = progress
    if message is not None:
        job.message = message
    if error is not None:
        job.error = error
    db.commit()


# === 對外入口 ===
def run_full_pipeline(project_id: int) -> None:
    """在背景執行緒中呼叫；自行管理 DB session。"""
    db = SessionLocal()
    try:
        ensure_jobs(db, project_id)
        project = db.get(Project, project_id)
        if project is None:
            return
        project.status = "generating"
        db.commit()

        for stage in Stage.ORDER:
            _run_stage(db, project_id, stage)

        project = db.get(Project, project_id)
        project.status = "done"
        db.commit()
    except Exception:  # noqa: BLE001 - 背景任務需吞例外並記錄
        project = db.get(Project, project_id)
        if project:
            project.status = "failed"
            db.commit()
    finally:
        db.close()


def run_single_stage(project_id: int, stage: str) -> None:
    db = SessionLocal()
    try:
        ensure_jobs(db, project_id)
        _run_stage(db, project_id, stage)
    finally:
        db.close()


def _run_stage(db: Session, project_id: int, stage: str) -> None:
    handler = _HANDLERS[stage]
    _update(db, project_id, stage, status=Status.RUNNING, progress=0, error="")
    try:
        handler(db, project_id)
        _update(db, project_id, stage, status=Status.DONE, progress=100)
    except Exception as exc:  # noqa: BLE001
        _update(
            db,
            project_id,
            stage,
            status=Status.FAILED,
            error=f"{exc}\n{traceback.format_exc()[-500:]}",
        )
        raise


# === 各階段實作 ===
def _stage_parse_chapters(db: Session, project_id: int) -> None:
    novel = db.scalar(
        select(Novel)
        .where(Novel.project_id == project_id)
        .order_by(Novel.id.desc())
    )
    if novel is None:
        raise ValueError("尚未上傳小說。")

    # 清除舊章節（連帶清 scenes/shots）
    for ch in db.scalars(select(Chapter).where(Chapter.project_id == project_id)):
        db.delete(ch)
    db.commit()

    chapters = parser.split_chapters(novel.raw_text, novel.format)
    if not chapters:
        raise ValueError("無法從小說內容拆出章節。")
    for i, ch in enumerate(chapters):
        db.add(
            Chapter(
                project_id=project_id,
                novel_id=novel.id,
                index=i,
                title=ch.title,
                content=ch.content,
            )
        )
    db.commit()
    _update(
        db, project_id, Stage.PARSE_CHAPTERS, message=f"拆出 {len(chapters)} 章"
    )


def _stage_parse_scenes(db: Session, project_id: int) -> None:
    chapters = list(
        db.scalars(
            select(Chapter)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index)
        )
    )
    if not chapters:
        raise ValueError("尚未拆章。")

    total = 0
    for ci, ch in enumerate(chapters):
        for sc in list(ch.scenes):
            db.delete(sc)
        scenes = parser.split_scenes(ch.content)
        for si, sc in enumerate(scenes):
            db.add(
                Scene(
                    chapter_id=ch.id,
                    index=si,
                    summary=sc.summary,
                    content=sc.content,
                )
            )
            total += 1
        db.commit()
        _update(
            db,
            project_id,
            Stage.PARSE_SCENES,
            progress=int((ci + 1) / len(chapters) * 100),
            message=f"累計 {total} 個場景",
        )


def _project_sample_text(db: Session, project_id: int) -> str:
    scenes = db.scalars(
        select(Scene)
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index, Scene.index)
    )
    buf: list[str] = []
    length = 0
    for sc in scenes:
        buf.append(sc.content)
        length += len(sc.content)
        if length >= SAMPLE_LIMIT:
            break
    return "\n".join(buf)


def _stage_extract_characters(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    sample = _project_sample_text(db, project_id)
    for c in db.scalars(select(Character).where(Character.project_id == project_id)):
        db.delete(c)
    db.commit()

    drafts = llm.extract_characters(sample)
    for d in drafts:
        db.add(
            Character(
                project_id=project_id,
                name=d.name,
                aliases=d.aliases,
                description=d.description,
                appearance=d.appearance,
            )
        )
    db.commit()
    _update(
        db,
        project_id,
        Stage.EXTRACT_CHARACTERS,
        message=f"抽取 {len(drafts)} 個角色",
    )


def _stage_extract_world(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    sample = _project_sample_text(db, project_id)
    for w in db.scalars(
        select(WorldSetting).where(WorldSetting.project_id == project_id)
    ):
        db.delete(w)
    db.commit()

    drafts = llm.extract_world(sample)
    for d in drafts:
        db.add(
            WorldSetting(
                project_id=project_id,
                category=d.category,
                name=d.name,
                description=d.description,
            )
        )
    db.commit()
    _update(
        db, project_id, Stage.EXTRACT_WORLD, message=f"抽取 {len(drafts)} 條設定"
    )


def _ordered_scenes(db: Session, project_id: int) -> list[Scene]:
    return list(
        db.scalars(
            select(Scene)
            .join(Chapter, Scene.chapter_id == Chapter.id)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index, Scene.index)
        )
    )


def _ordered_shots(db: Session, project_id: int) -> list[Shot]:
    return list(
        db.scalars(
            select(Shot)
            .join(Scene, Shot.scene_id == Scene.id)
            .join(Chapter, Scene.chapter_id == Chapter.id)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index, Scene.index, Shot.index)
        )
    )


def _stage_generate_storyboard(db: Session, project_id: int) -> None:
    llm = get_llm_adapter()
    scenes = _ordered_scenes(db, project_id)
    if not scenes:
        raise ValueError("尚未拆場景。")

    # 清除舊分鏡
    for sh in _ordered_shots(db, project_id):
        db.delete(sh)
    db.commit()

    total = 0
    for i, scene in enumerate(scenes):
        drafts = llm.generate_storyboard(scene.content)
        for si, d in enumerate(drafts):
            db.add(
                Shot(
                    scene_id=scene.id,
                    index=si,
                    shot_description=d.shot_description,
                    image_prompt=d.image_prompt,
                    narration_text=d.narration_text,
                    duration=d.duration,
                )
            )
            total += 1
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_STORYBOARD,
            progress=int((i + 1) / len(scenes) * 100),
            message=f"累計 {total} 個分鏡",
        )


def _stage_generate_images(db: Session, project_id: int) -> None:
    image = get_image_adapter()
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡。")

    for i, shot in enumerate(shots):
        # 清掉此 shot 既有 image asset
        for a in [a for a in shot.assets if a.type == "image"]:
            db.delete(a)
        db.commit()

        path = settings.image_output(project_id, shot.id)
        result = image.generate(
            shot.image_prompt or shot.shot_description,
            path,
            settings.video_width,
            settings.video_height,
        )
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="image",
                path=str(result.path),
                status="done",
                adapter=image.name,
                meta=result.meta,
            )
        )
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_IMAGES,
            progress=int((i + 1) / len(shots) * 100),
            message=f"{i + 1}/{len(shots)} 張圖片",
        )


def _stage_generate_audio(db: Session, project_id: int) -> None:
    tts = get_tts_adapter()
    voice_id = get_tts_tools_config().voice_id
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡。")

    for i, shot in enumerate(shots):
        for a in [a for a in shot.assets if a.type == "audio"]:
            db.delete(a)
        db.commit()

        path = settings.voice_output(project_id, shot.id)
        result = tts.synthesize(shot.narration_text, voice_id, path)
        db.add(
            Asset(
                project_id=project_id,
                shot_id=shot.id,
                type="audio",
                path=str(result.path),
                status="done",
                adapter=tts.name,
                meta=result.meta,
            )
        )
        # 用實際音訊長度校正鏡頭時長
        shot.duration = result.duration
        db.commit()
        _update(
            db,
            project_id,
            Stage.GENERATE_AUDIO,
            progress=int((i + 1) / len(shots) * 100),
            message=f"{i + 1}/{len(shots)} 段旁白",
        )


def _stage_compose_video(db: Session, project_id: int) -> None:
    video = get_video_adapter()
    shots = _ordered_shots(db, project_id)
    if not shots:
        raise ValueError("尚未生成分鏡。")

    compose: list[ComposeShot] = []
    for shot in shots:
        img = next((a for a in shot.assets if a.type == "image"), None)
        aud = next((a for a in shot.assets if a.type == "audio"), None)
        if img is None:
            continue
        compose.append(
            ComposeShot(
                image_path=Path(img.path),
                audio_path=Path(aud.path) if aud else None,
                duration=shot.duration,
                subtitle=shot.narration_text,
            )
        )
    if not compose:
        raise ValueError("沒有可用的圖片素材，無法合成影片。")

    out_path = settings.project_storage(project_id) / "video" / "output.mp4"
    # 清除舊影片紀錄
    for v in db.scalars(select(Video).where(Video.project_id == project_id)):
        db.delete(v)
    db.commit()

    result = video.compose(
        compose,
        out_path,
        settings.video_width,
        settings.video_height,
        settings.video_fps,
    )
    db.add(
        Video(
            project_id=project_id,
            path=str(result.path),
            status="done",
            duration=result.duration,
            resolution=result.resolution,
        )
    )
    db.commit()
    _update(
        db,
        project_id,
        Stage.COMPOSE_VIDEO,
        message=f"影片時長 {result.duration}s",
    )


_HANDLERS = {
    Stage.PARSE_CHAPTERS: _stage_parse_chapters,
    Stage.PARSE_SCENES: _stage_parse_scenes,
    Stage.EXTRACT_CHARACTERS: _stage_extract_characters,
    Stage.EXTRACT_WORLD: _stage_extract_world,
    Stage.GENERATE_STORYBOARD: _stage_generate_storyboard,
    Stage.GENERATE_IMAGES: _stage_generate_images,
    Stage.GENERATE_AUDIO: _stage_generate_audio,
    Stage.COMPOSE_VIDEO: _stage_compose_video,
}
