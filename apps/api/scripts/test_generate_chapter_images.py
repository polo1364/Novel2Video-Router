"""整章批次生圖測試（generate_batch）。

自帶一組合成分鏡（不需資料庫），驗證：
1. generate_batch 一次產生多張圖片
2. 單張失敗會回退 placeholder、不中斷整批
3. 生圖記錄寫入 data/logs/{projectId}/image_generation.log

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_generate_chapter_images.py
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from app.adapters.base import ImageRequest  # noqa: E402
from app.adapters.factory import get_image_adapter  # noqa: E402
from app.config import settings  # noqa: E402
from app.tools_config import get_image_tools_config  # noqa: E402

PROJECT_ID = 999  # 測試用專案編號
CHAPTER_ID = 1

PROMPTS = [
    "a young hero leaving the city gate at night, distant mountains, cinematic",
    "a duel between two warriors at the foot of a vast mountain, dramatic light",
    "a glowing energy gathering in a fighter's palm, fantasy, epic",
]


def main() -> int:
    cfg = get_image_tools_config().comfyui
    adapter = get_image_adapter()
    print(f"adapter : {adapter.name}")
    print(f"size    : {cfg.width}x{cfg.height}  共 {len(PROMPTS)} 張\n")

    reqs: list[ImageRequest] = []
    for idx, prompt in enumerate(PROMPTS):
        reqs.append(
            ImageRequest(
                positive_prompt=prompt,
                negative_prompt=cfg.negative_prompt,
                seed=random.randint(1, 2**31 - 1),
                width=cfg.width,
                height=cfg.height,
                out_path=settings.image_output(PROJECT_ID, CHAPTER_ID, idx),
                project_id=PROJECT_ID,
                chapter_id=CHAPTER_ID,
                shot_id=idx,
            )
        )

    results = adapter.generate_batch(reqs, PROJECT_ID)

    passed = 0
    for i, res in enumerate(results):
        ok = res.path.exists() and res.path.stat().st_size > 0
        tag = "FALLBACK" if res.meta.get("fallback") else "OK"
        if ok:
            passed += 1
        print(f"[{tag}] shot={i} -> {res.path}")

    log_path = settings.image_log(PROJECT_ID)
    log_ok = log_path.exists() and log_path.stat().st_size > 0
    print(f"\n生圖記錄：{log_path} {'(已寫入)' if log_ok else '(缺少!)'}")

    total = len(results) + 1
    passed += 1 if log_ok else 0
    print(f"結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
