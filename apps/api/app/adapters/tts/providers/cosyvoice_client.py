"""CosyVoice 低階 API 呼叫（唯一需要隨 CosyVoice 版本調整的檔案）。

不同版本 / 部署的 CosyVoice HTTP API 介面可能不同。**若 endpoint 或請求格式不同，
只需修改本檔的 `ENDPOINT` 與 `_build_request` / `_extract_audio`，不要動其他檔案。**

預設假設（對應常見的 CosyVoice FastAPI runtime）：
    POST {baseUrl}/inference_sft
    form-data: tts_text=<文字>, spk_id=<voiceId>
    回傳：audio bytes（wav 或 raw PCM）

本模組只負責「送請求 -> 取得音訊 bytes -> 轉成統一 wav」，
所有重試 / 切段 / fallback 由上層 CosyVoiceAdapter 處理。
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import httpx

from ....tools_config import CosyVoiceConfig

# === 可替換區（依 CosyVoice 版本調整）===
ENDPOINT = "/inference_sft"
HTTP_TIMEOUT = 120.0


def _build_request(cfg: CosyVoiceConfig, text: str, voice_id: str) -> dict:
    """組出 httpx POST 參數。不同版本 API 在此調整。"""
    return {
        "url": ENDPOINT,
        "data": {
            "tts_text": text,
            "spk_id": voice_id or cfg.voice_id,
            "speed": cfg.speed,
        },
    }


def _extract_audio(resp: httpx.Response) -> bytes:
    """從回應取出音訊 bytes。不同版本 API 在此調整。"""
    ctype = resp.headers.get("content-type", "")
    if ctype.startswith("application/json") or ctype.startswith("text/"):
        raise RuntimeError(f"CosyVoice 回傳非音訊（content-type={ctype}）：{resp.text[:200]}")
    data = resp.content
    if not data:
        raise RuntimeError("CosyVoice 回傳空音訊")
    return data
# === 可替換區結束 ===


def synthesize_segment(
    cfg: CosyVoiceConfig,
    text: str,
    voice_id: str,
    out_path: Path,
    ffmpeg_bin: str = "ffmpeg",
) -> Path:
    """呼叫 CosyVoice 合成單段，輸出統一格式 wav 到 out_path。失敗則 raise。"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    base = cfg.base_url.rstrip("/")
    req = _build_request(cfg, text, voice_id)
    with httpx.Client(base_url=base, timeout=HTTP_TIMEOUT) as client:
        resp = client.post(req["url"], data=req.get("data"))
        resp.raise_for_status()
        audio = _extract_audio(resp)
    _standardize(audio, out_path, cfg.sample_rate, ffmpeg_bin)
    return out_path


def _standardize(
    raw: bytes, out_path: Path, sample_rate: int, ffmpeg_bin: str
) -> None:
    """把回傳音訊統一轉成 pcm_s16le wav（Video Composer 可讀取）。

    - RIFF 開頭：當作 wav 餵給 ffmpeg。
    - 否則：當作 raw s16le mono PCM（依 sample_rate）。
    """
    is_wav = raw[:4] == b"RIFF"
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        if is_wav:
            cmd = [ffmpeg_bin, "-y", "-i", str(tmp_path)]
        else:
            cmd = [
                ffmpeg_bin, "-y",
                "-f", "s16le", "-ar", str(sample_rate), "-ac", "1",
                "-i", str(tmp_path),
            ]
        cmd += ["-ar", str(sample_rate), "-ac", "1", "-c:a", "pcm_s16le", str(out_path)]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            tail = proc.stderr.decode("utf-8", errors="ignore")[-500:]
            raise RuntimeError(f"音訊轉檔失敗：{tail}")
    finally:
        tmp_path.unlink(missing_ok=True)


def health_check(cfg: CosyVoiceConfig) -> bool:
    """檢查 CosyVoice 服務是否可連線（不送合成請求）。"""
    base = cfg.base_url.rstrip("/")
    try:
        resp = httpx.get(base, timeout=5)
        return resp.status_code < 500
    except httpx.HTTPError:
        return False
