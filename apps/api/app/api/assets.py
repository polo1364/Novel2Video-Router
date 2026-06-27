from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Asset, Chapter, Scene, Shot, Video
from ..schemas import VideoOut

router = APIRouter(prefix="/api", tags=["assets"])


@router.get("/projects/{project_id}/shots")
def list_project_shots(project_id: int, db: Session = Depends(get_db)):
    """回傳專案所有分鏡（依章節/場景/鏡頭排序），含圖片與音訊 asset id。"""
    shots = db.scalars(
        select(Shot)
        .join(Scene, Shot.scene_id == Scene.id)
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == project_id)
        .order_by(Chapter.index, Scene.index, Shot.index)
    )
    items = []
    for shot in shots:
        image = next((a for a in shot.assets if a.type == "image"), None)
        audio = next((a for a in shot.assets if a.type == "audio"), None)
        items.append(
            {
                "id": shot.id,
                "scene_id": shot.scene_id,
                "index": shot.index,
                "shot_description": shot.shot_description,
                "image_prompt": shot.image_prompt,
                "narration_text": shot.narration_text,
                "duration": shot.duration,
                "image_asset_id": image.id if image else None,
                "audio_asset_id": audio.id if audio else None,
            }
        )
    return items


@router.get("/assets/{asset_id}/file")
def get_asset_file(asset_id: int, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="找不到資產")
    path = Path(asset.path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="資產檔案不存在")
    media = "image/png" if asset.type == "image" else "audio/wav"
    return FileResponse(path, media_type=media)


@router.get("/projects/{project_id}/video", response_model=VideoOut | None)
def get_project_video(project_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Video)
        .filter(Video.project_id == project_id, Video.label == "final")
        .order_by(Video.id.desc())
        .first()
    ) or (
        db.query(Video)
        .filter(Video.project_id == project_id)
        .order_by(Video.id.desc())
        .first()
    )


@router.get("/projects/{project_id}/videos", response_model=list[VideoOut])
def list_project_videos(project_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Video)
        .filter(Video.project_id == project_id)
        .order_by(Video.id)
        .all()
    )


@router.get("/videos/{video_id}/file")
def get_video_file(video_id: int, db: Session = Depends(get_db)):
    video = db.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="找不到影片")
    path = Path(video.path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="影片檔案不存在")
    return FileResponse(path, media_type="video/mp4", filename="output.mp4")
