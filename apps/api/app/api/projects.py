from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Chapter,
    Character,
    Novel,
    Project,
    Scene,
    Shot,
    Video,
    WorldSetting,
)
from ..schemas import (
    ChapterOut,
    CharacterOut,
    ProjectCreate,
    ProjectOut,
    ProjectStats,
    SceneOut,
    ShotOut,
    WorldSettingOut,
)

router = APIRouter(prefix="/api", tags=["projects"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="找不到專案")
    return project


@router.post("/projects", response_model=ProjectOut)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(name=payload.name, description=payload.description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return list(db.scalars(select(Project).order_by(Project.id.desc())))


@router.get("/projects/{project_id}", response_model=ProjectStats)
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)

    chapter_count = db.scalar(
        select(func.count(Chapter.id)).where(Chapter.project_id == project_id)
    )
    scene_count = db.scalar(
        select(func.count(Scene.id))
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
    )
    shot_count = db.scalar(
        select(func.count(Shot.id))
        .join(Scene, Shot.scene_id == Scene.id)
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
    )
    character_count = db.scalar(
        select(func.count(Character.id)).where(
            Character.project_id == project_id
        )
    )
    has_video = (
        db.scalar(
            select(Video.id).where(
                Video.project_id == project_id, Video.status == "done"
            )
        )
        is not None
    )
    has_novel = (
        db.scalar(select(Novel.id).where(Novel.project_id == project_id))
        is not None
    )

    return ProjectStats(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status,
        created_at=project.created_at,
        updated_at=project.updated_at,
        chapter_count=chapter_count or 0,
        scene_count=scene_count or 0,
        shot_count=shot_count or 0,
        character_count=character_count or 0,
        has_novel=has_novel,
        has_video=has_video,
    )


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)
    db.delete(project)
    db.commit()
    return {"ok": True}


@router.get("/projects/{project_id}/chapters", response_model=list[ChapterOut])
def list_chapters(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    return list(
        db.scalars(
            select(Chapter)
            .where(Chapter.project_id == project_id)
            .order_by(Chapter.index)
        )
    )


@router.get("/chapters/{chapter_id}/scenes", response_model=list[SceneOut])
def list_scenes(chapter_id: int, db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(Scene)
            .where(Scene.chapter_id == chapter_id)
            .order_by(Scene.index)
        )
    )


@router.get("/scenes/{scene_id}/shots", response_model=list[ShotOut])
def list_shots(scene_id: int, db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(Shot).where(Shot.scene_id == scene_id).order_by(Shot.index)
        )
    )


@router.get(
    "/projects/{project_id}/characters", response_model=list[CharacterOut]
)
def list_characters(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    return list(
        db.scalars(
            select(Character)
            .where(Character.project_id == project_id)
            .order_by(Character.id)
        )
    )


@router.get(
    "/projects/{project_id}/world", response_model=list[WorldSettingOut]
)
def list_world(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    return list(
        db.scalars(
            select(WorldSetting)
            .where(WorldSetting.project_id == project_id)
            .order_by(WorldSetting.id)
        )
    )
