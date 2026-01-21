# tests/smoke/smoke_clip_match.py
from pathlib import Path
from PIL import Image

from src.vision.clip_matcher import ClipMatcher, ClipConfig
from src.dsl.dsl_to_clip import make_text_candidates

BASE_DIR = Path(__file__).resolve().parents[2]
CROPS_DIR = BASE_DIR / "assets" / "crops"

def main():
    crops_dir = CROPS_DIR
    imgs = sorted(list(crops_dir.glob("*.jpg")) + list(crops_dir.glob("*.png")))
    assert imgs, "Put some person crops into assets/crops/*.jpg"

    cfg = ClipConfig(model_name="ViT-B-32", pretrained="laion2b_s34b_b79k", device="cuda", fp16=True)
    clip = ClipMatcher(cfg)
    clip.warmup()

    # 임시 DSL 샘플(나중에 qwen_parser 출력 연결)
    dsl = {
        "must": [
            {"attr": "upper_color", "value": "red"},
            {"attr": "has_item", "value": "backpack"},
        ]
    }
    texts = make_text_candidates(dsl)

    print("TEXT CANDIDATES:", texts)
    for p in imgs[:10]:
        img = Image.open(p).convert("RGB")
        scores = clip.score(img, texts)
        best_i = max(range(len(scores)), key=lambda i: scores[i])
        print(f"{p.name:30s} best={best_i} score={scores[best_i]:.4f} all={['%.4f'%s for s in scores]}")

if __name__ == "__main__":
    main()
