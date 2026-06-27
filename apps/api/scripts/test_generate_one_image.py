"""產生單張圖片測試。

使用目前設定的 image adapter（comfyui / mock）生成一張圖片並驗證輸出。
ComfyUI 不可用時會自動回退 placeholder（仍會產出圖片）。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_generate_one_image.py
    .\\.venv\\Scripts\\python.exe scripts\\test_generate_one_image.py "a lone swordsman on a misty mountain, cinematic"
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


def main() -> int:
    prompt = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "a lone swordsman standing on a misty mountain peak at dawn, "
        "cinematic lighting, highly detailed, 16:9"
    )
    cfg = get_image_tools_config().comfyui
    adapter = get_image_adapter()

    out_path = settings.data_path / "images" / "test" / "0" / "one.png"
    req = ImageRequest(
        positive_prompt=prompt,
        negative_prompt=cfg.negative_prompt,
        seed=random.randint(1, 2**31 - 1),
        width=cfg.width,
        height=cfg.height,
        out_path=out_path,
        project_id=0,
        chapter_id=0,
        shot_id=0,
    )

    print(f"adapter : {adapter.name}")
    print(f"prompt  : {prompt}")
    print(f"seed    : {req.seed}  size: {req.width}x{req.height}")
    print("生成中 ...")

    result = adapter.generate_image(req)

    ok = result.path.exists() and result.path.stat().st_size > 0
    tag = "FALLBACK(placeholder)" if result.meta.get("fallback") else "OK"
    print(f"[{tag}] 輸出：{result.path} ({result.path.stat().st_size if ok else 0} bytes)")
    if result.meta.get("reason"):
        print(f"       reason: {result.meta['reason']}")

    if ok:
        print("\n結果：1/1 通過")
        return 0
    print("\n結果：0/1 失敗（未產出圖片）")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
