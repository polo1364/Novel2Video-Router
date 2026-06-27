from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Project
from ..models import Novel
from ..schemas import NovelOut

router = APIRouter(prefix="/api", tags=["novels"])

_ALLOWED = {"txt": "txt", "md": "md", "markdown": "md"}


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "big5"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


@router.post("/projects/{project_id}/novel", response_model=NovelOut)
async def upload_novel(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="找不到專案")

    filename = file.filename or "novel.txt"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    fmt = _ALLOWED.get(ext)
    if fmt is None:
        raise HTTPException(
            status_code=400, detail="僅支援 .txt / .md / .markdown 檔案"
        )

    raw = await file.read()
    text = _decode(raw).replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise HTTPException(status_code=400, detail="檔案內容為空")

    # 保存原始檔到 storage
    novel_dir = settings.project_storage(project_id) / "novel"
    novel_dir.mkdir(parents=True, exist_ok=True)
    (novel_dir / filename).write_text(text, encoding="utf-8")

    novel = Novel(
        project_id=project_id,
        filename=filename,
        format=fmt,
        raw_text=text,
        char_count=len(text),
    )
    db.add(novel)
    # 上傳後回到 pending（等待執行 pipeline）；若先前失敗也重置
    project.status = "pending"
    db.commit()
    db.refresh(novel)
    return novel


@router.get("/projects/{project_id}/novel", response_model=NovelOut | None)
def get_latest_novel(project_id: int, db: Session = Depends(get_db)):
    novel = (
        db.query(Novel)
        .filter(Novel.project_id == project_id)
        .order_by(Novel.id.desc())
        .first()
    )
    return novel
