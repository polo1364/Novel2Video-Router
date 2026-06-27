"""ComfyUI 生圖 adapter。

流程（generate_image）：
1. 讀取 workflow JSON 範本（config.workflow_path；未設定則用內建預設 workflow）。
2. 注入 positivePrompt / negativePrompt / seed / width / height（及 steps/cfg/sampler 等）。
3. POST {base}/prompt 送出 workflow，取得 prompt_id。
4. 輪詢 {base}/history/{prompt_id} 直到完成。
5. GET {base}/view 下載圖片，存到 req.out_path。

錯誤處理：
- ComfyUI 未啟動 / workflow 不存在 / 生圖失敗 → 回退 Pillow placeholder，
  並在 ImageResult.meta 標記 fallback 與 reason（由 generate_batch 寫入 image log）。
"""
from __future__ import annotations

import json
import random
import time
import uuid
from pathlib import Path

import httpx

from ...tools_config import ComfyUIConfig
from ..base import ImageRequest, ImageResult
from .base import ImageAdapter
from .mock import MockImageAdapter


class WorkflowNotFoundError(FileNotFoundError):
    pass


class ComfyUIAdapter(ImageAdapter):
    name = "comfyui"

    def __init__(self, config: ComfyUIConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self._fallback_impl = MockImageAdapter()

    def health_check(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/system_stats", timeout=5)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def generate_image(self, req: ImageRequest) -> ImageResult:
        req.out_path.parent.mkdir(parents=True, exist_ok=True)
        seed = req.seed or random.randint(1, 2**31 - 1)
        try:
            return self._generate_via_comfyui(req, seed)
        except Exception as exc:  # noqa: BLE001 - 任何失敗都回退 placeholder
            return self._fallback(req, reason=str(exc))

    # === ComfyUI 實作 ===
    def _generate_via_comfyui(self, req: ImageRequest, seed: int) -> ImageResult:
        client_id = uuid.uuid4().hex
        workflow = self._build_workflow(req, seed)

        with httpx.Client(base_url=self.base_url, timeout=30) as client:
            prompt_id = self._submit(client, workflow, client_id)
            outputs = self._wait_for_outputs(client, prompt_id)
            image_info = self._first_image(outputs)
            data = self._download(client, image_info)

        req.out_path.write_bytes(data)
        return ImageResult(
            path=req.out_path,
            width=req.width,
            height=req.height,
            meta={
                "adapter": self.name,
                "fallback": False,
                "prompt": req.positive_prompt,
                "negative_prompt": req.negative_prompt,
                "seed": seed,
                "model": self.config.checkpoint,
            },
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
        deadline = time.time() + self.config.timeout
        while time.time() < deadline:
            resp = client.get(f"/history/{prompt_id}")
            if resp.status_code == 200:
                entry = resp.json().get(prompt_id)
                if entry:
                    status = entry.get("status", {})
                    if status.get("status_str") == "error":
                        raise RuntimeError("ComfyUI 任務執行失敗（status=error）")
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

    # === workflow 組裝 ===
    def _build_workflow(self, req: ImageRequest, seed: int) -> dict:
        if self.config.workflow_path:
            return self._load_workflow_template(req, seed)
        return self._default_workflow(req, seed)

    def _load_workflow_template(self, req: ImageRequest, seed: int) -> dict:
        path = Path(self.config.workflow_path)
        if not path.is_absolute():
            from ...config import BASE_DIR

            path = BASE_DIR / path
        if not path.exists():
            raise WorkflowNotFoundError(f"找不到 workflow 範本：{path}")

        # 範本為合法 JSON（佔位符以字串 sentinel 表示），解析後再依型別注入。
        workflow = json.loads(path.read_text(encoding="utf-8"))
        str_map = {
            "%positive%": req.positive_prompt,
            "%negative%": req.negative_prompt,
            "%sampler%": self.config.sampler_name,
            "%scheduler%": self.config.scheduler,
            "%checkpoint%": self.config.checkpoint,
        }
        num_map = {
            "%seed%": seed,
            "%steps%": self.config.steps,
            "%cfg%": self.config.cfg,
            "%width%": req.width,
            "%height%": req.height,
        }
        return _inject(workflow, str_map, num_map)

    def _default_workflow(self, req: ImageRequest, seed: int) -> dict:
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
                "inputs": {
                    "width": req.width,
                    "height": req.height,
                    "batch_size": 1,
                },
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": req.positive_prompt, "clip": ["4", 1]},
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": req.negative_prompt, "clip": ["4", 1]},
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

    # === 回退 ===
    def _fallback(self, req: ImageRequest, reason: str) -> ImageResult:
        result = self._fallback_impl.generate_image(req)
        result.meta.update(
            {"adapter": self.name, "fallback": True, "reason": reason[:200]}
        )
        return result


def _inject(node, str_map: dict, num_map: dict):
    """遞迴替換 workflow 中的字串 sentinel：

    - 整個值等於數值 sentinel（如 "%seed%"）→ 換成對應數字（保持型別）。
    - 字串中含字串 sentinel（如 "%positive%, masterpiece"）→ 做字串替換。
    """
    if isinstance(node, dict):
        return {k: _inject(v, str_map, num_map) for k, v in node.items()}
    if isinstance(node, list):
        return [_inject(v, str_map, num_map) for v in node]
    if isinstance(node, str):
        if node in num_map:
            return num_map[node]
        out = node
        for token, value in str_map.items():
            if token in out:
                out = out.replace(token, value)
        return out
    return node
