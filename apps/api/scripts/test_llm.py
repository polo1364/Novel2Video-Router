"""LLM Adapter 測試指令。

驗證：
1. 顯示目前 LLM 設定（provider / model / baseUrl）
2. 測試 Ollama 是否連線（provider=ollama 時）
3. 測試章節拆分（規則式 parser）
4. 測試分鏡 JSON 生成
5. 測試角色資料庫生成
6. （附帶）世界觀抽取

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\test_llm.py

說明：
- 依 config/models.json 的 defaultProvider 決定使用 mock 或 ollama。
- 若設為 ollama 但連線失敗，連線測試會 FAIL；domain 方法會自動回退 mock，
  因此仍會看到結果，但代表目前並未真正使用 Ollama。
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

from app.adapters.factory import get_llm_adapter  # noqa: E402
from app.llm_config import get_llm_config  # noqa: E402
from app.services import parser  # noqa: E402

SAMPLE_NOVEL = """第一章 啟程

夜色深沉，林動站在玄黃城的城門下，望著遠方連綿的群山。
他握緊拳頭，知道這一去便是生死未卜。綾月在他身旁，輕聲說：「保重。」

第二章 試煉

蒼茫山腳下，一道黑影攔住去路。那人冷笑，拔劍相向。
林動深吸一口氣，元力在掌心匯聚成光。
"""

SAMPLE_SCENE = (
    "夜色深沉，林動站在玄黃城的城門下，望著遠方連綿的群山。"
    "他握緊拳頭，知道這一去便是生死未卜。綾月在他身旁，輕聲說：「保重。」"
    "風起了，落葉打著旋。林動沒有回頭，一步步走入黑暗。"
)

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
    cfg = get_llm_config()
    section("目前 LLM 設定")
    print(f"  provider = {cfg.provider}")
    if cfg.provider == "ollama":
        print(f"  baseUrl  = {cfg.base_url}")
        print(f"  model    = {cfg.model_name}")
        print(f"  retries  = {cfg.max_retries}, timeout = {cfg.timeout}s")

    llm = get_llm_adapter()

    section("Ollama 連線測試")
    if cfg.provider == "ollama":
        healthy = llm.health_check()
        detail = ""
        if healthy and hasattr(llm, "list_models"):
            models = llm.list_models()
            detail = f"已安裝模型：{', '.join(models) if models else '（無）'}"
            if cfg.model_name not in models:
                detail += f"｜注意：設定的 {cfg.model_name} 不在清單，請先 ollama pull"
        check(healthy, "Ollama 可連線（/api/tags）", detail)
        if not healthy:
            print(
                "  提示：請先啟動 Ollama 並 pull 模型，例如：\n"
                "        ollama serve\n"
                f"        ollama pull {cfg.model_name}\n"
                "  目前 domain 測試會自動回退 mock（非真正使用 Ollama）。"
            )
    else:
        print("  provider 非 ollama，略過連線測試。")
        check(True, "連線測試（mock 不需連線）")

    section("章節拆分（規則式 parser）")
    chapters = parser.split_chapters(SAMPLE_NOVEL, "txt")
    check(len(chapters) >= 2, "拆出 >=2 章", str(len(chapters)))
    for c in chapters:
        print(f"    - {c.title}")

    section("分鏡 JSON 生成")
    shots = llm.generate_storyboard(SAMPLE_SCENE)
    ok_shots = len(shots) >= 1 and all(
        s.narration_text and s.image_prompt for s in shots
    )
    check(ok_shots, "產生 >=1 個有效分鏡（含旁白與生圖提示詞）", f"{len(shots)} 鏡頭")
    for s in shots[:3]:
        print(f"    - [{s.duration}s] {s.shot_description[:30]} | {s.narration_text[:20]}")

    section("角色資料庫生成")
    chars = llm.extract_characters(SAMPLE_NOVEL)
    check(len(chars) >= 1, "抽取 >=1 個角色", f"{len(chars)} 角色")
    for c in chars[:5]:
        print(f"    - {c.name}（{c.description[:24]}）")

    section("世界觀抽取（附帶）")
    worlds = llm.extract_world(SAMPLE_NOVEL)
    check(len(worlds) >= 1, "抽取 >=1 條世界觀設定", f"{len(worlds)} 條")
    for w in worlds[:5]:
        print(f"    - [{w.category}] {w.name}")

    section("結果")
    passed = sum(1 for ok, _ in _results if ok)
    total = len(_results)
    print(f"  通過 {passed}/{total}")
    if passed == total:
        print("\nLLM Adapter 測試全部通過。")
        return 0
    print("\n有測試未通過，請檢查上方 FAIL 項目。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
