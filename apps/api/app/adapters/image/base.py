"""生圖 adapter 抽象介面（可切換 mock / comfyui）。

公開介面：
- health_check() -> bool
- generate_image(req: ImageRequest) -> ImageResult
- generate_batch(reqs, project_id) -> list[ImageResult]

generate_batch 內建錯誤處理：單張失敗會回退 placeholder 並記錄到
data/logs/{projectId}/image_generation.log，不會中斷整批（整章影片）。
"""
from __future__ import annotations

import abc
import random
from pathlib import Path

from ..base import ImageRequest, ImageResult


class ImageAdapter(abc.ABC):
    name = "base"

    @abc.abstractmethod
    def health_check(self) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def generate_image(self, req: ImageRequest) -> ImageResult:
        """依請求生成單張圖片並存到 req.out_path。"""
        raise NotImplementedError

    def generate_batch(
        self, reqs: list[ImageRequest], project_id: int
    ) -> list[ImageResult]:
        from ...logging_utils import get_image_logger

        log = get_image_logger(project_id)
        results: list[ImageResult] = []
        for req in reqs:
            try:
                res = self.generate_image(req)
            except Exception as exc:  # noqa: BLE001 - 單張失敗不可中斷整批
                res = self._placeholder(req, reason=str(exc))
                log.error(
                    "FAIL shot=%s seed=%s reason=%s -> placeholder=%s",
                    req.shot_id,
                    req.seed,
                    exc,
                    res.path,
                )
            else:
                fb = res.meta.get("fallback")
                if fb:
                    log.warning(
                        "FALLBACK shot=%s seed=%s reason=%s prompt=%s -> %s",
                        req.shot_id,
                        req.seed,
                        res.meta.get("reason", ""),
                        req.positive_prompt[:80],
                        res.path,
                    )
                else:
                    log.info(
                        "OK shot=%s seed=%s prompt=%s -> %s",
                        req.shot_id,
                        req.seed,
                        req.positive_prompt[:80],
                        res.path,
                    )
            results.append(res)
        return results

    def _placeholder(self, req: ImageRequest, reason: str) -> ImageResult:
        """任何 adapter 都能保證產出的 placeholder（最後防線）。"""
        from .mock import MockImageAdapter

        res = MockImageAdapter().generate_image(req)
        res.meta.update({"adapter": self.name, "fallback": True, "reason": reason[:200]})
        return res

    # 向後相容的便捷方法
    def generate(
        self, prompt: str, out_path: Path, width: int, height: int
    ) -> ImageResult:
        req = ImageRequest(
            positive_prompt=prompt,
            out_path=out_path,
            width=width,
            height=height,
            seed=random.randint(1, 2**31 - 1),
        )
        return self.generate_image(req)
