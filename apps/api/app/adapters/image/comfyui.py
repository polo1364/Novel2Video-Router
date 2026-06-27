"""ComfyUI 生圖 adapter。

流程：
1. 組出 text-to-image workflow（預設內建，或讀取 workflowPath 範本）。
2. POST {base}/prompt 送出 workflow，取得 prompt_id。
3. 輪詢 {base}/history/{prompt_id} 直到完成（查詢生成狀態）。
4. 從 history 取得 SaveImage 輸出，GET {base}/view 下載圖片並存到 out_path。

若 ComfyUI 不可用（連線失敗、模型缺失、逾時等），自動回退到 Pillow placeholder。
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

import httpx

from ...tools_config import ComfyUIConfig
from ..base import ImageResult
from .base import ImageAdapter
from .mock import MockImageAdapter


class ComfyUIAdapter(ImageAdapter):
    name = "comfyui"

    def __init__(self, config: ComfyUIConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self._fallback_impl = MockImageAdapter()

    def generate(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            return self._generate_via_comfyui(prompt, out_path, width, height)
        except Exception as exc:  # noqa: BLE001 - 任何失敗都回退 placeholder
            return self._fallback(prompt, out_path, width, height, reason=str(exc))

    # === ComfyUI 實作 ===
    def _generate_via_comfyui(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        client_id = uuid.uuid4().hex
        workflow = self._build_workflow(prompt, width, height)

        with httpx.Client(base_url=self.base_url, timeout=30) as client:
            prompt_id = self._submit(client, workflow, client_id)
            outputs = self._wait_for_outputs(client, prompt_id)
            image_info = self._first_image(outputs)
            data = self._download(client, image_info)

        out_path.write_bytes(data)
        return ImageResult(
            path=out_path,
            width=width,
            height=height,
            meta={"adapter": self.name, "prompt": prompt, "model": self.config.checkpoint},
        )

    def _submit(self, client: httpx.Client, workflow: dict, client_id: str) -> str:
        resp = client.post(
            "/prompt", json={"prompt": workflow, "client_id": client_id}
        )
        resp.raise_for_status()
        prompt_id = resp.json().get("prompt_id")
        if not prompt_id:
            raise RuntimeError("ComfyUI 未回傳 prompt_id")
        return prompt_id

    def _wait_for_outputs(self, client: httpx.Client, prompt_id: str) -> dict:
        """輪詢 /history/{prompt_id} 查詢生成狀態，直到有輸出或逾時。"""
        deadline = time.time() + self.config.timeout
        while time.time() < deadline:
            resp = client.get(f"/history/{prompt_id}")
            if resp.status_code == 200:
                history = resp.json()
                entry = history.get(prompt_id)
                if entry:
                    status = entry.get("status", {})
                    if status.get("status_str") == "error":
                        raise RuntimeError("ComfyUI 任務執行失敗")
                    outputs = entry.get("outputs")
                    if outputs:
                        return outputs
            time.sleep(self.config.poll_interval)
        raise TimeoutError("等待 ComfyUI 生成逾時")

    @staticmethod
    def _first_image(outputs: dict) -> dict:
        for node_output in outputs.values():
            images = node_output.get("images")
            if images:
                return images[0]
        raise RuntimeError("ComfyUI 輸出中找不到圖片")

    def _download(self, client: httpx.Client, image_info: dict) -> bytes:
        params = {
            "filename": image_info.get("filename", ""),
            "subfolder": image_info.get("subfolder", ""),
            "type": image_info.get("type", "output"),
        }
        resp = client.get("/view", params=params)
        resp.raise_for_status()
        return resp.content

    def _build_workflow(self, prompt: str, width: int, height: int) -> dict:
        if self.config.workflow_path:
            return self._load_workflow_template(prompt, width, height)
        return self._default_workflow(prompt, width, height)

    def _default_workflow(self, prompt: str, width: int, height: int) -> dict:
        seed = uuid.uuid4().int % (2**32)
        return {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": seed,
                    "steps": self.config.steps,
                    "cfg": self.config.cfg,
                    "sampler_name": self.config.sampler_name,
                    "scheduler": self.config.scheduler,
                    "denoise": 1.0,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": self.config.checkpoint},
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {"width": width, "height": height, "batch_size": 1},
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": prompt, "clip": ["4", 1]},
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": self.config.negative_prompt, "clip": ["4", 1]},
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": "novel2video", "images": ["8", 0]},
            },
        }

    def _load_workflow_template(
        self, prompt: str, width: int, height: int
    ) -> dict:
        """讀取自訂 workflow 範本並替換佔位符。"""
        path = Path(self.config.workflow_path)
        if not path.is_absolute():
            from ...config import BASE_DIR

            path = BASE_DIR / path
        raw = path.read_text(encoding="utf-8")
        raw = (
            raw.replace("%positive%", _escape(prompt))
            .replace("%negative%", _escape(self.config.negative_prompt))
            .replace("%width%", str(width))
            .replace("%height%", str(height))
            .replace("%seed%", str(uuid.uuid4().int % (2**32)))
            .replace("%checkpoint%", _escape(self.config.checkpoint))
        )
        return json.loads(raw)

    # === 回退 ===
    def _fallback(
        self, prompt: str, out_path: Path, width: int, height: int, reason: str
    ) -> ImageResult:
        result = self._fallback_impl.generate(prompt, out_path, width, height)
        result.meta.update(
            {"adapter": self.name, "fallback": True, "reason": reason[:200]}
        )
        return result

    def health(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/system_stats", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False


def _escape(text: str) -> str:
    """供字串替換進 JSON 字串值時跳脫雙引號與反斜線。"""
    return json.dumps(text)[1:-1]
