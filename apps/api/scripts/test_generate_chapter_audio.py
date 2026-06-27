"""整章批次配音測試（synthesize_batch）。

自帶一組合成旁白（不需資料庫），驗證：
1. synthesize_batch 一次產生多段 wav
2. 每段 wav 可被 ffprobe 取得長度
3. 配音記錄寫入 data/logs/{projectId}/tts_generation.log
4. 寫出 audio_manifest.json 並檢查欄位齊全

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_generate_chapter_audio.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

from app.adapters.base import TTSRequest  # noqa: E402
from app.adapters.factory import get_tts_adapter  # noqa: E402
from app.config import settings  # noqa: E402
from app.tools_config import get_tts_tools_config  # noqa: E402

PROJECT_ID = 998
CHAPTER_ID = 1
NARRATIONS = [
    "夜色深沉，少年站在玄黃城的城門下，望著遠方連綿的群山。",
    "蒼茫山腳下，一道黑影攔住去路，那人冷笑著拔劍相向。",
    "他深吸一口氣，元力在掌心匯聚成耀眼的光芒。",
]


def main() -> int:
    cfg = get_tts_tools_config()
    tts = get_tts_adapter()
    print(f"provider : {tts.name}")
    print(f"voiceId  : {cfg.voice_id}  共 {len(NARRATIONS)} 段\n")

    reqs = [
        TTSRequest(
            text=text,
            out_path=settings.voice_output(PROJECT_ID, CHAPTER_ID, idx),
            voice_id=cfg.voice_id,
            project_id=PROJECT_ID,
            chapter_id=CHAPTER_ID,
            shot_id=idx,
        )
        for idx, text in enumerate(NARRATIONS)
    ]

    results = tts.synthesize_batch(reqs, PROJECT_ID)

    passed = 0
    manifest = []
    for i, (req, res) in enumerate(zip(reqs, results)):
        dur = tts.get_audio_duration(res.path)
        ok = res.path.exists() and dur > 0
        if ok:
            passed += 1
        tag = "FALLBACK" if res.meta.get("fallback") else "OK"
        print(f"[{tag}] shot={i} dur={dur:.2f}s -> {res.path}")
        manifest.append(
            {
                "projectId": PROJECT_ID,
                "chapterId": CHAPTER_ID,
                "shotId": i,
                "narration": req.text,
                "voiceId": req.voice_id,
                "provider": res.meta.get("provider", tts.name),
                "audioPath": str(res.path),
                "duration": res.duration,
                "status": res.meta.get("status", "ok"),
                "error": res.meta.get("error"),
            }
        )

    # 寫出 manifest
    mpath = settings.audio_manifest(PROJECT_ID)
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(
        json.dumps(
            {"projectId": PROJECT_ID, "count": len(manifest), "items": manifest},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    log_ok = settings.tts_log(PROJECT_ID).exists()
    manifest_ok = mpath.exists() and all(
        all(k in it for k in ("shotId", "provider", "audioPath", "duration", "status"))
        for it in manifest
    )
    print(f"\n配音記錄：{settings.tts_log(PROJECT_ID)} {'(OK)' if log_ok else '(缺少!)'}")
    print(f"audio_manifest：{mpath} {'(OK)' if manifest_ok else '(欄位不齊!)'}")

    total = len(results) + 2
    passed += (1 if log_ok else 0) + (1 if manifest_ok else 0)
    print(f"結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
