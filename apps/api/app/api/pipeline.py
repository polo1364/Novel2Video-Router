from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Job, Project, Stage, Status
from ..schemas import JobOut, PipelineStatus
from ..services import orchestrator
from ..workers import runner

router = APIRouter(prefix="/api", tags=["pipeline"])


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="找不到專案")
    return project


@router.post("/projects/{project_id}/pipeline/run")
def run_pipeline(project_id: int, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    orchestrator.ensure_jobs(db, project_id)
    started = runner.start_full_pipeline(project_id)
    if not started:
        raise HTTPException(status_code=409, detail="該專案 pipeline 正在執行中")
    return {"started": True, "stages": Stage.ORDER}


@router.post("/projects/{project_id}/pipeline/run/{stage}")
def run_stage(project_id: int, stage: str, db: Session = Depends(get_db)):
    _get_project(db, project_id)
    if stage not in Stage.RUNNABLE:
        raise HTTPException(status_code=400, detail=f"未知階段：{stage}")
    orchestrator.ensure_jobs(db, project_id)
    started = runner.start_stage(project_id, stage)
    if not started:
        raise HTTPException(status_code=409, detail="該專案 pipeline 正在執行中")
    return {"started": True, "stage": stage}


@router.get(
    "/projects/{project_id}/pipeline/status", response_model=PipelineStatus
)
def pipeline_status(project_id: int, db: Session = Depends(get_db)):
    project = _get_project(db, project_id)
    jobs = {
        j.stage: j
        for j in db.scalars(select(Job).where(Job.project_id == project_id))
    }

    ordered: list[Job] = []
    for stage in Stage.ORDER:
        job = jobs.get(stage)
        if job is None:
            job = Job(
                id=0,
                project_id=project_id,
                stage=stage,
                status=Status.PENDING,
                progress=0,
            )
        ordered.append(job)

    overall = int(sum(j.progress for j in ordered) / len(Stage.ORDER))

    current = None
    for j in ordered:
        if j.status == Status.RUNNING:
            current = j.stage
            break
    if current is None:
        for j in ordered:
            if j.status in (Status.PENDING, Status.FAILED):
                current = j.stage
                break

    return PipelineStatus(
        project_id=project_id,
        project_status=project.status,
        overall_progress=overall,
        current_stage=current,
        stages=[JobOut.model_validate(j) for j in ordered],
    )
