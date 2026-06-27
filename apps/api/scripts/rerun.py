"""一鍵重跑單一階段，不需整條 pipeline 從頭跑。

用法（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\rerun.py <projectId> <stage>

可用 stage：
    parse_chapters | parse_scenes |
    extract_characters | extract_world |
    generate_storyboard | refine_image_prompts |
    generate_images | generate_audio | compose_video

範例：
    重跑角色：     python scripts/rerun.py 1 extract_characters
    重跑分鏡：     python scripts/rerun.py 1 generate_storyboard
    重跑生圖提示： python scripts/rerun.py 1 refine_image_prompts
"""
from __future__ import annotations

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Job, Project, Stage  # noqa: E402
from app.services import orchestrator  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        print("可重跑階段：", ", ".join(Stage.RUNNABLE))
        return 2

    try:
        project_id = int(argv[0])
    except ValueError:
        print(f"projectId 必須是整數，收到：{argv[0]}")
        return 2
    stage = argv[1]
    if stage not in Stage.RUNNABLE:
        print(f"未知階段：{stage}")
        print("可重跑階段：", ", ".join(Stage.RUNNABLE))
        return 2

    init_db()
    db = SessionLocal()
    project = db.get(Project, project_id)
    if project is None:
        print(f"找不到專案 id={project_id}")
        return 1
    db.close()

    print(f"重跑專案 {project_id} 的階段：{stage} …")
    orchestrator.run_single_stage(project_id, stage)

    db = SessionLocal()
    job = db.scalar(
        select(Job).where(Job.project_id == project_id, Job.stage == stage)
    )
    if job is None:
        print("未取得 job 狀態。")
        db.close()
        return 1
    print(f"狀態：{job.status}｜進度：{job.progress}%｜訊息：{job.message}")
    if job.error:
        print(f"錯誤：{job.error[:300]}")
    db.close()
    return 0 if job.status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
