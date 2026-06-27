"""ComfyUI 連線與設定檢查。

驗證：
1. 顯示目前 image 設定（provider / baseUrl / workflowPath / 尺寸 / 參數）
2. 檢查 workflow 範本檔是否存在且為合法 JSON
3. healthCheck：ComfyUI 是否啟動（GET /system_stats）

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_comfyui.py

說明：
- provider 由 config/tools.json 的 image.defaultProvider 決定（comfyui / mock）。
- ComfyUI 未啟動時 healthCheck 會 FAIL；實際生圖會自動回退 placeholder，
  代表並未真正使用 ComfyUI。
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

from app.adapters.factory import get_image_adapter  # noqa: E402
from app.config import BASE_DIR  # noqa: E402
from app.tools_config import get_image_tools_config  # noqa: E402


def main() -> int:
    cfg = get_image_tools_config()
    comfy = cfg.comfyui
    print("=== ComfyUI 設定 ===")
    print(f"provider     : {cfg.provider}")
    print(f"baseUrl      : {comfy.base_url}")
    print(f"workflowPath : {comfy.workflow_path}")
    print(f"checkpoint   : {comfy.checkpoint}")
    print(f"size         : {comfy.width}x{comfy.height}")
    print(
        f"params       : steps={comfy.steps} cfg={comfy.cfg} "
        f"sampler={comfy.sampler_name} scheduler={comfy.scheduler}"
    )

    passed = 0
    total = 0

    # 1) workflow 範本檢查
    total += 1
    if comfy.workflow_path:
        path = Path(comfy.workflow_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        if not path.exists():
            print(f"[FAIL] workflow 範本不存在：{path}")
        else:
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                print(f"[FAIL] workflow 範本不是合法 JSON：{exc}")
            else:
                print(f"[OK]   workflow 範本存在且為合法 JSON：{path}")
                passed += 1
    else:
        print("[OK]   未設定 workflowPath，將使用內建預設 workflow")
        passed += 1

    # 2) healthCheck
    total += 1
    adapter = get_image_adapter()
    if cfg.provider != "comfyui":
        print(f"[SKIP] 目前 provider={cfg.provider}，未啟用 ComfyUI（生圖將用 placeholder）")
        total -= 1
    elif adapter.health_check():
        print(f"[OK]   ComfyUI 連線成功：{comfy.base_url}")
        passed += 1
    else:
        print(
            f"[FAIL] 無法連線 ComfyUI：{comfy.base_url}\n"
            "       請先啟動 ComfyUI（python main.py），生圖會自動回退 placeholder。"
        )

    print(f"\n結果：{passed}/{total} 通過")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
