"""環境檢查腳本。

檢查 Novel2Video 所需的工具與服務，輸出 PASS / WARN / FAIL 報告與修正建議。

核心環境（必須）：Node.js、Python、FFmpeg、Ollama。
選用服務（未啟動只 WARN，不視為失敗）：ComfyUI、CosyVoice。

執行方式（於 apps/api 目錄）：
    .\\.venv\\Scripts\\python.exe scripts\\check_environment.py

結束碼：0 = 核心環境可用；1 = 有核心項目 FAIL。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_DIR))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass

import httpx  # noqa: E402

from app.config import settings  # noqa: E402

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
_results: list[tuple[str, str, str, str, bool]] = []
# (status, name, detail, suggestion, is_core)


def record(status: str, name: str, detail: str = "", suggestion: str = "", core: bool = False) -> None:
    _results.append((status, name, detail, suggestion, core))


def _load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _run_version(exe: str, args: list[str]) -> str | None:
    """執行 `exe args` 取得版本字串；失敗回 None。"""
    resolved = shutil.which(exe) or exe
    try:
        proc = subprocess.run(
            [resolved, *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="ignore").strip().splitlines()[0] if proc.stdout else ""


# === 各項檢查 ===
def check_node() -> None:
    ver = _run_version("node", ["--version"])
    if ver:
        record(PASS, "Node.js", ver, core=True)
    else:
        record(
            FAIL, "Node.js", "找不到 node",
            "安裝 Node.js LTS：https://nodejs.org/ （前端 apps/web 需要）",
            core=True,
        )


def check_npm() -> None:
    ver = _run_version("npm", ["--version"])
    if ver:
        record(PASS, "npm", f"v{ver}")
    else:
        record(
            WARN, "npm", "找不到 npm",
            "npm 通常隨 Node.js 一併安裝；請重裝 Node.js 或檢查 PATH。",
        )


def check_python() -> None:
    record(PASS, "Python", sys.version.split()[0] + f"（{Path(sys.executable).name}）", core=True)


def _ffmpeg_bins(tools: dict) -> tuple[str, str]:
    ff = tools.get("ffmpeg", {}) or {}
    ffmpeg = ff.get("path") or settings.ffmpeg_bin
    ffprobe = ff.get("ffprobePath") or settings.ffprobe_bin
    return ffmpeg, ffprobe


def check_ffmpeg(tools: dict) -> None:
    ffmpeg, ffprobe = _ffmpeg_bins(tools)
    ver = _run_version(ffmpeg, ["-version"])
    if ver:
        record(PASS, "FFmpeg", f"{ver} （{ffmpeg}）", core=True)
    else:
        record(
            FAIL, "FFmpeg", f"無法執行：{ffmpeg}",
            "安裝 FFmpeg 並加入 PATH，或在 config/tools.json 設定 ffmpeg.path。",
            core=True,
        )
    pver = _run_version(ffprobe, ["-version"])
    if pver:
        record(PASS, "ffprobe", f"{pver} （{ffprobe}）")
    else:
        record(
            WARN, "ffprobe", f"無法執行：{ffprobe}",
            "ffprobe 通常隨 FFmpeg 一併安裝（影片/音訊長度量測需要）。",
        )


def _resolve_ollama(models: dict) -> tuple[str, str]:
    """從 models.json 取得 ollama baseUrl 與解析後 model 名稱。"""
    providers = models.get("providers", {}) or {}
    o = providers.get("ollama", {}) or {}
    base = o.get("baseUrl") or o.get("base_url") or "http://localhost:11434"
    model = o.get("model") or o.get("modelName") or "qwen3-coder"
    presets = o.get("presets", {}) or {}
    model = presets.get(model, model)
    return base.rstrip("/"), model


def check_ollama(models: dict) -> None:
    base, model = _resolve_ollama(models)
    tags: list[str] = []
    reachable = False
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=5)
        reachable = resp.status_code == 200
        if reachable:
            tags = [m.get("name", "") for m in resp.json().get("models", [])]
    except httpx.HTTPError:
        reachable = False

    if not reachable:
        record(
            FAIL, "Ollama", f"無法連線 {base}",
            "安裝並啟動 Ollama：https://ollama.com/ ，預設埠 11434。",
            core=True,
        )
        record(
            WARN, "Ollama model", f"未檢查（服務未啟動），需要 {model}",
            f"啟動後執行：ollama pull {model}",
        )
        return

    record(PASS, "Ollama", f"已連線 {base}（{len(tags)} 個模型）", core=True)
    # model 比對：允許忽略 :tag 後綴
    def _norm(n: str) -> str:
        return n.split(":")[0]
    found = any(t == model or _norm(t) == _norm(model) for t in tags)
    if found:
        record(PASS, "Ollama model", f"已安裝 {model}")
    else:
        record(
            WARN, "Ollama model", f"找不到 {model}；已安裝：{', '.join(tags) or '無'}",
            f"執行：ollama pull {model}",
        )


def _install_path_check(name: str, install_path: str, suggestion: str) -> None:
    if not install_path:
        record(WARN, f"{name} installPath", "未設定（選用）",
               f"如已安裝，可在 config/tools.json 填 {name} 的 installPath 以便檢查。")
        return
    p = Path(install_path)
    if p.exists():
        record(PASS, f"{name} installPath", str(p))
    else:
        record(WARN, f"{name} installPath", f"路徑不存在：{p}", suggestion)


def check_comfyui(tools: dict) -> None:
    img = (tools.get("image", {}) or {}).get("providers", {}) or {}
    comfy = img.get("comfyui", {}) or {}
    base = (comfy.get("baseUrl") or "http://127.0.0.1:8188").rstrip("/")
    _install_path_check(
        "ComfyUI", comfy.get("installPath", ""),
        "下載 ComfyUI：https://github.com/comfyanonymous/ComfyUI",
    )
    if _api_reachable(f"{base}/system_stats"):
        record(PASS, "ComfyUI API", f"已連線 {base}")
    else:
        record(
            WARN, "ComfyUI API", f"未連線 {base}（選用）",
            "啟動 ComfyUI（python main.py）；未啟動時生圖會自動 fallback placeholder。",
        )


def check_cosyvoice(tools: dict) -> None:
    tts = (tools.get("tts", {}) or {}).get("providers", {}) or {}
    cosy = tts.get("cosyvoice", {}) or {}
    base = (cosy.get("baseUrl") or "http://127.0.0.1:50000").rstrip("/")
    _install_path_check(
        "CosyVoice", cosy.get("installPath", ""),
        "下載 CosyVoice：https://github.com/FunAudioLLM/CosyVoice",
    )
    if _api_reachable(base):
        record(PASS, "CosyVoice API", f"已連線 {base}")
    else:
        record(
            WARN, "CosyVoice API", f"未連線 {base}（選用）",
            "啟動 CosyVoice 服務；未啟動時配音會自動 fallback mock 靜音。",
        )


def _api_reachable(url: str) -> bool:
    try:
        return httpx.get(url, timeout=5).status_code < 500
    except httpx.HTTPError:
        return False


# === 報告 ===
_ICON = {PASS: "[PASS]", WARN: "[WARN]", FAIL: "[FAIL]"}


def main() -> int:
    tools = _load_json(settings.tools_config_path)
    models = _load_json(settings.models_config_path)

    print("=== Novel2Video 環境檢查 ===\n")
    print("-- 核心環境（必須）--")
    check_node()
    check_npm()
    check_python()
    check_ffmpeg(tools)
    check_ollama(models)

    print()  # 報告統一在下方輸出
    print("-- 選用服務（未啟動只警告）--")
    check_comfyui(tools)
    check_cosyvoice(tools)

    # 統一輸出
    print("\n=== 報告 ===")
    for status, name, detail, suggestion, _core in _results:
        line = f"{_ICON[status]} {name}"
        if detail:
            line += f"：{detail}"
        print(line)
        if status != PASS and suggestion:
            print(f"        ↳ 建議：{suggestion}")

    n_pass = sum(1 for r in _results if r[0] == PASS)
    n_warn = sum(1 for r in _results if r[0] == WARN)
    n_fail = sum(1 for r in _results if r[0] == FAIL)
    core_fail = [r[1] for r in _results if r[0] == FAIL and r[4]]

    print(f"\n統計：PASS {n_pass} / WARN {n_warn} / FAIL {n_fail}")
    if not core_fail:
        print("核心環境可用 ✓（Node / Python / FFmpeg / Ollama 正常）")
        if n_warn:
            print("（部分選用項目為 WARN，不影響核心流程，可依建議補齊。）")
        return 0
    print(f"核心環境不可用 ✗：{', '.join(core_fail)}")
    print("請依上方建議修正核心項目後再執行 pipeline。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
