# src/vision/clip_matcher.py
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple, Union

import torch
from PIL import Image

try:
    import open_clip
except ImportError as e:
    raise RuntimeError("pip install open_clip_torch") from e


@dataclass
class ClipConfig:
    model_name: str = "ViT-B-32"
    pretrained: str = "laion2b_s34b_b79k"
    device: str = "cuda"
    fp16: bool = True


class ClipMatcher:
    def __init__(self, cfg: ClipConfig):
        self.cfg = cfg
        self.device = torch.device(cfg.device if torch.cuda.is_available() else "cpu")

        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            cfg.model_name, pretrained=cfg.pretrained, device=self.device
        )
        self.tokenizer = open_clip.get_tokenizer(cfg.model_name)

        self.model.eval()
        if cfg.fp16 and self.device.type == "cuda":
            self.model = self.model.half()

        # warmup (optional): small dummy forward to stabilize first-latency
        self._warmed = False

    @torch.inference_mode()
    def warmup(self):
        if self._warmed:
            return
        img = Image.new("RGB", (224, 224), (0, 0, 0))
        txt = ["a person"]
        _ = self.score(img, txt)
        self._warmed = True

    @torch.inference_mode()
    def encode_image(self, image: Union[Image.Image, "np.ndarray"]) -> torch.Tensor:
        if not isinstance(image, Image.Image):
            # lazy import to avoid hard dependency
            import numpy as np
            if isinstance(image, np.ndarray):
                image = Image.fromarray(image[:, :, ::-1]) if image.shape[-1] == 3 else Image.fromarray(image)
            else:
                raise TypeError("image must be PIL.Image or numpy ndarray")

        x = self.preprocess(image).unsqueeze(0).to(self.device)
        if self.cfg.fp16 and self.device.type == "cuda":
            x = x.half()

        feat = self.model.encode_image(x)
        feat = feat / feat.norm(dim=-1, keepdim=True)
        return feat  # [1, D]

    @torch.inference_mode()
    def encode_text(self, texts: List[str]) -> torch.Tensor:
        tokens = self.tokenizer(texts).to(self.device)
        feat = self.model.encode_text(tokens)
        feat = feat / feat.norm(dim=-1, keepdim=True)
        return feat  # [T, D]

    @torch.inference_mode()
    def score(self, image: Union[Image.Image, "np.ndarray"], texts: List[str]) -> List[float]:
        img_f = self.encode_image(image)          # [1, D]
        txt_f = self.encode_text(texts)           # [T, D]
        sims = (img_f @ txt_f.T).squeeze(0)       # [T]
        return sims.detach().float().cpu().tolist()

    @torch.inference_mode()
    def best(self, image, texts: List[str]) -> Tuple[int, float]:
        scores = self.score(image, texts)
        best_i = max(range(len(scores)), key=lambda i: scores[i])
        return best_i, scores[best_i]

@dataclass
class ClipConfig:
    model_name: str = "ViT-B-32"
    pretrained: str = "laion2b_s34b_b79k"
    device: str = "cuda"
    fp16: bool = True

    @staticmethod
    def normalize_device(device: str) -> str:
        d = (device or "").strip().lower()
        if d in ("", "auto"):
            return "cuda"
        if d in ("gpu", "cuda", "cuda:0"):
            return "cuda"
        if d.startswith("cuda:"):
            # e.g. cuda:1
            return d
        if d in ("cpu",):
            return "cpu"
        # 마지막 방어: torch.device가 받을 수 있는 문자열이면 그대로 둠
        return d

class ClipMatcher:
    def __init__(self, cfg: ClipConfig):
        self.cfg = cfg

        dev = ClipConfig.normalize_device(cfg.device)
        if not torch.cuda.is_available():
            dev = "cpu"
        self.device = torch.device(dev)
        self.cfg.device = dev