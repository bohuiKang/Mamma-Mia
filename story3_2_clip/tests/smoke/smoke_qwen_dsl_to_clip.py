from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Optional

from PIL import Image

# ------------------------------------------------------------
# Project root auto-detect (cwd 무관)
# ------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve()
# repo 루트가 "S14P11B101"라는 전제를 사용 (이름 바뀌면 여기만 수정)
while PROJECT_ROOT.name != "S14P11B101":
    if PROJECT_ROOT.parent == PROJECT_ROOT:
        raise RuntimeError("Project root not found (expected folder name: S14P11B101)")
    PROJECT_ROOT = PROJECT_ROOT.parent

# ------------------------------------------------------------
# Add story3_2_clip to sys.path so 'src.*' imports work reliably
# ------------------------------------------------------------
STORY3_2_ROOT = PROJECT_ROOT / "story3_2_clip"
sys.path.insert(0, str(STORY3_2_ROOT))

# ------------------------------------------------------------
# Auto-locate qwen_parser.py anywhere under repo and import QwenParser
# ------------------------------------------------------------
qwen_matches = list(PROJECT_ROOT.rglob("qwen_parser.py"))
if not qwen_matches:
    raise FileNotFoundError("qwen_parser.py not found under the repository root")

# choose the shallowest path (most top-level)
qwen_matches.sort(key=lambda p: len(p.parts))
QWEN_PARSER_PATH = qwen_matches[0]
sys.path.insert(0, str(QWEN_PARSER_PATH.parent))

try:
    from qwen_parser import QwenParser  # type: ignore
except Exception as e:
    raise ImportError(f"Failed to import QwenParser from: {QWEN_PARSER_PATH}") from e

print("Using qwen_parser:", QWEN_PARSER_PATH)

# ------------------------------------------------------------
# CLIP + DSL-to-CLIP
# ------------------------------------------------------------
from src.vision.clip_matcher import ClipMatcher, ClipConfig
from src.dsl.dsl_to_clip import make_text_candidates_v1

# ------------------------------------------------------------
# Paths (cwd 무관)
# ------------------------------------------------------------
CROPS_DIR = STORY3_2_ROOT / "assets" / "crops"


def _pick_one_crop() -> Path:
    imgs = list(CROPS_DIR.glob("*.jpg")) + list(CROPS_DIR.glob("*.png")) + list(CROPS_DIR.glob("*.jpeg"))
    if not imgs:
        raise FileNotFoundError(f"No crops found under: {CROPS_DIR}")
    # deterministic
    imgs.sort()
    return imgs[0]


def main():
    # 1) 자연어 명령 (실제 데모 입력)
    user_query = "빨간 상의를 입고 가방을 멘 사람 찾아줘"

    # 2) Qwen → DSL (v1 schema dict)
    parser = QwenParser()
    result = parser.parse(user_query)
    
    print("ATTEMPTS:", result.attempts)
    print("RAW_OUTPUT_SNIP:", result.raw_output[-400:])
    
    dsl_obj = result.obj
    print("DSL:", dsl_obj)

    # 3) DSL(v1 clauses) → CLIP 텍스트 후보
    texts = make_text_candidates_v1(dsl_obj)
    print("CLIP TEXTS:", texts)

    # 4) CLIP 로드
    cfg = ClipConfig(device="cuda", fp16=True)
    clip = ClipMatcher(cfg)
    clip.warmup()

    # 5) 사람 crop 로드
    img_path = _pick_one_crop()
    img = Image.open(img_path).convert("RGB")
    print("CROP:", img_path.name)

    # 6) 점수 계산
    scores = clip.score(img, texts)
    for t, s in zip(texts, scores):
        print(f"{t:55s} -> {s:.4f}")

    best_i = max(range(len(scores)), key=lambda i: scores[i])
    print("\nBEST MATCH:", texts[best_i], scores[best_i])


if __name__ == "__main__":
    main()
