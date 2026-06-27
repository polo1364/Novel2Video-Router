"""端到端 pipeline（真實 TTS adapter 在迴圈內）測試。

與 test_pipeline.py 不同：本測試「不」用 FORCE_MOCK 強制 TTS，
而是讓 pipeline 透過真實的 TTS Adapter（依 config 預設為 cosyvoice）。
LLM 與生圖仍以 mock 取代（避免依賴 Ollama / ComfyUI），但 TTS 走真實 adapter，
CosyVoice 未啟動時應自動 fallback mock，pipeline 仍須完成。

驗證：
- pipeline 完成（completed）
- 每個 shot 有 audio asset
- audio_manifest 正確記錄 provider / fallback / duration
- 影片成功合成

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_pipeline_real_tts.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

TEST_ROOT = API_DIR / "data" / "test_run_real_tts"
if TEST_ROOT.exists():
    shutil.rmtree(TEST_ROOT, ignore_errors=True)
TEST_ROOT.mkdir(parents=True, exist_ok=True)

# 注意：不設 FORCE_MOCK，讓 TTS 走真實 adapter（cosyvoice）
os.environ["DATA_DIR"] = str(TEST_ROOT)
os.environ["LOG_DIR"] = str(TEST_ROOT / "logs")
os.environ["DATABASE_URL"] = f"sqlite:///{(TEST_ROOT / 'test.sqlite3').as_posix()}"

from sqlalchemy import func, select  # noqa: E402

from app.adapters.image.mock import MockImageAdapter  # noqa: E402
from app.adapters.llm.mock import MockLLMAdapter  # noqa: E402
from app.config import settings  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Asset, Novel, Project, ProjectStatus  # noqa: E402
from app.services import orchestrator  # noqa: E402
from app.tools_config import get_tts_tools_config  # noqa: E402

# 只把 LLM / 生圖換成 mock，TTS 維持真實 adapter（透過介面）
orchestrator.get_llm_adapter = lambda: MockLLMAdapter()
orchestrator.get_image_adapter = lambda: MockImageAdapter()

SAMPLE = """第一章 啟程

夜色深沉，林動站在玄黃城的城門下，望著遠方連綿的群山。他握緊拳頭。

第二章 試煉

蒼茫山腳下，一道黑影攔住去路。林動深吸一口氣，元力在掌心匯聚成光。
"""

_results: list[tuple[bool, str]] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    _results.append((ok, label))
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" -> {detail}" if detail else ""))


def main() -> int:
    cfg = get_tts_tools_config()
    print(f"=== TTS provider = {cfg.provider}（真實 adapter，離線時 fallback mock）===")

    init_db()
    db = SessionLocal()
    project = Project(name="real tts 測試")
    db.add(project)
    db.commit()
    db.refresh(project)
    pid = project.id
    db.add(Novel(project_id=pid, filename="s.txt", format="txt", raw_text=SAMPLE, char_count=len(SAMPLE)))
    db.commit()
    db.close()

    orchestrator.run_full_pipeline(pid)

    db = SessionLocal()
    project = db.get(Project, pid)
    check(project.status == ProjectStatus.COMPLETED, "pipeline 完成", project.status)

    n_aud = db.scalar(
        select(func.count(Asset.id)).where(Asset.project_id == pid, Asset.type == "audio")
    )
    check(n_aud and n_aud > 0, "每個分鏡有 audio asset", str(n_aud))
    db.close()

    # audio_manifest 檢查
    mpath = settings.audio_manifest(pid)
    check(mpath.exists(), "audio_manifest.json 存在", str(mpath))
    if mpath.exists():
        data = json.loads(mpath.read_text(encoding="utf-8"))
        items = data.get("items", [])
        check(len(items) == n_aud, "manifest 筆數 = audio 數", f"{len(items)}/{n_aud}")
        ok_fields = all(
            all(k in it for k in ("provider", "fallbackProvider", "isFallback", "duration", "status"))
            for it in items
        )
        check(ok_fields, "manifest 欄位齊全（provider/fallback/duration/status）")
        providers = {it.get("provider") for it in items}
        check(cfg.provider in providers, f"manifest 記錄 provider={cfg.provider}", str(providers))
        durs_ok = all(float(it.get("duration") or 0) > 0 for it in items)
        check(durs_ok, "每段 duration > 0（Composer 可讀取）")

    # 影片
    vid = settings.final_video_output(pid)
    check(vid.exists() and vid.stat().st_size > 0, "完整影片合成成功", vid.name)

    print("\n=== 結果 ===")
    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"  通過 {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
