"""一鍵 MVP 端到端測試。

在「未接入真實 Ollama / ComfyUI / TTS」的前提下，用純 mock 走完整條 pipeline，
驗證：上傳 -> 拆章 -> 拆場景 -> 角色/世界觀 -> 分鏡 -> 圖片 -> 旁白 ->
逐章影片 -> 合併完整影片，並檢查容錯（缺圖/缺音自動補）。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_pipeline.py

使用獨立的測試資料夾與資料庫（data/test_run/），不會污染正式資料。
結束碼 0 代表全部通過，非 0 代表有失敗項目。
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent  # apps/api
sys.path.insert(0, str(API_DIR))

# Windows 主控台預設非 UTF-8，避免中文輸出亂碼
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

# === 隔離測試環境（務必在 import app 之前設定）===
TEST_ROOT = API_DIR / "data" / "test_run"
if TEST_ROOT.exists():
    shutil.rmtree(TEST_ROOT, ignore_errors=True)
TEST_ROOT.mkdir(parents=True, exist_ok=True)

os.environ["FORCE_MOCK"] = "1"  # LLM / Image / TTS 一律走 mock
os.environ["DATA_DIR"] = str(TEST_ROOT)
os.environ["LOG_DIR"] = str(TEST_ROOT / "logs")
os.environ["DATABASE_URL"] = (
    f"sqlite:///{(TEST_ROOT / 'test.sqlite3').as_posix()}"
)

from sqlalchemy import func, select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import (  # noqa: E402
    Asset,
    Chapter,
    Job,
    Novel,
    Project,
    ProjectStatus,
    Scene,
    Shot,
    Stage,
    Status,
    Video,
)
from app.services import orchestrator  # noqa: E402

SAMPLE = """第一章 啟程

夜色深沉，林動站在玄黃城的城門下，望著遠方連綿的群山。
他握緊拳頭，知道這一去便是生死未卜。綾月在他身旁，輕聲說：「保重。」

風起了，落葉打著旋。林動沒有回頭，一步步走入黑暗。

第二章 試煉

蒼茫山腳下，一道黑影攔住去路。那人冷笑，拔劍相向。
林動深吸一口氣，元力在掌心匯聚成光。兩人身形交錯，劍氣縱橫。

良久，黑影敗退，消失在林間。林動喘著氣，繼續前行。
"""

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    mark = "PASS" if ok else "FAIL"
    line = f"  [{mark}] {label}"
    if detail:
        line += f" -> {detail}"
    print(line)


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> int:
    init_db()
    db = SessionLocal()

    section("建立專案並上傳小說")
    project = Project(name="MVP 測試")
    db.add(project)
    db.commit()
    db.refresh(project)
    pid = project.id
    db.add(
        Novel(
            project_id=pid,
            filename="sample.txt",
            format="txt",
            raw_text=SAMPLE,
            char_count=len(SAMPLE),
        )
    )
    db.commit()
    check(True, f"建立專案 id={pid} 並寫入小說（{len(SAMPLE)} 字）")

    section("執行完整 pipeline（純 mock）")
    db.close()
    orchestrator.run_full_pipeline(pid)
    db = SessionLocal()

    project = db.get(Project, pid)
    check(
        project.status == ProjectStatus.COMPLETED,
        "專案狀態為 completed",
        project.status,
    )

    section("檢查各階段 Job 狀態")
    jobs = {
        j.stage: j
        for j in db.scalars(select(Job).where(Job.project_id == pid))
    }
    for stage in Stage.ORDER:
        job = jobs.get(stage)
        check(
            job is not None and job.status == Status.DONE,
            f"階段 {stage} = done",
            (job.status if job else "缺少") + (f" / {job.error[:60]}" if job and job.error else ""),
        )

    section("檢查資料產出")
    n_ch = db.scalar(
        select(func.count(Chapter.id)).where(Chapter.project_id == pid)
    )
    n_sc = db.scalar(
        select(func.count(Scene.id))
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == pid)
    )
    n_sh = db.scalar(
        select(func.count(Shot.id))
        .join(Scene, Shot.scene_id == Scene.id)
        .join(Chapter, Scene.chapter_id == Chapter.id)
        .where(Chapter.project_id == pid)
    )
    n_img = db.scalar(
        select(func.count(Asset.id)).where(
            Asset.project_id == pid, Asset.type == "image"
        )
    )
    n_aud = db.scalar(
        select(func.count(Asset.id)).where(
            Asset.project_id == pid, Asset.type == "audio"
        )
    )
    check(n_ch >= 2, "拆出 >=2 章", str(n_ch))
    check(n_sc >= 1, "產生場景", str(n_sc))
    check(n_sh >= 1, "產生分鏡", str(n_sh))
    check(n_img == n_sh, "每個分鏡有圖片", f"{n_img}/{n_sh}")
    check(n_aud == n_sh, "每個分鏡有旁白", f"{n_aud}/{n_sh}")

    section("檢查影片輸出")
    vids = list(
        db.scalars(
            select(Video).where(Video.project_id == pid).order_by(Video.id)
        )
    )
    chapter_vids = [v for v in vids if v.label.startswith("chapter_")]
    final_vids = [v for v in vids if v.label == "final"]
    check(len(chapter_vids) >= 2, "逐章影片 >=2 支", str(len(chapter_vids)))
    for v in chapter_vids:
        p = Path(v.path)
        check(
            v.status == "done" and p.exists() and p.stat().st_size > 0,
            f"{v.label} 檔案存在且非空",
            p.name,
        )
    check(len(final_vids) == 1, "完整影片 full.mp4 各一支", str(len(final_vids)))
    if final_vids:
        fp = Path(final_vids[0].path)
        check(
            fp.exists() and fp.stat().st_size > 0,
            "full.mp4 存在且非空",
            f"{fp.name} ({fp.stat().st_size if fp.exists() else 0} bytes)",
        )

    section("檢查記錄檔")
    log_file = TEST_ROOT / "logs" / f"{pid}.log"
    check(log_file.exists() and log_file.stat().st_size > 0, "logs/{pid}.log 已寫入")

    section("容錯測試：刪除部分圖片/音訊後重跑合成")
    shots = list(
        db.scalars(
            select(Shot)
            .join(Scene, Shot.scene_id == Scene.id)
            .join(Chapter, Scene.chapter_id == Chapter.id)
            .where(Chapter.project_id == pid)
            .order_by(Shot.id)
        )
    )
    removed_img = removed_aud = None
    if shots:
        img_a = next((a for a in shots[0].assets if a.type == "image"), None)
        aud_a = next((a for a in shots[0].assets if a.type == "audio"), None)
        if img_a and Path(img_a.path).exists():
            Path(img_a.path).unlink()
            removed_img = Path(img_a.path)
        if aud_a and Path(aud_a.path).exists():
            Path(aud_a.path).unlink()
            removed_aud = Path(aud_a.path)
    check(
        removed_img is not None and removed_aud is not None,
        "已刪除一個分鏡的圖片與音訊檔",
    )
    db.close()
    orchestrator.run_single_stage(pid, Stage.COMPOSE_VIDEO)
    db = SessionLocal()
    if removed_img:
        check(removed_img.exists(), "缺失圖片已自動補回 placeholder")
    if removed_aud:
        check(removed_aud.exists(), "缺失音訊已自動補回靜音")
    final_after = db.scalar(
        select(Video).where(Video.project_id == pid, Video.label == "final")
    )
    check(
        final_after is not None
        and Path(final_after.path).exists()
        and final_after.status == "done",
        "容錯後仍成功合成完整影片",
    )

    db.close()

    section("結果")
    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"  通過 {passed}/{total}")
    if passed == total:
        print(f"\n所有測試通過。影片輸出位於：{TEST_ROOT / 'videos' / str(pid)}")
        return 0
    print("\n有測試未通過，請檢查上方 FAIL 項目與 logs。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
