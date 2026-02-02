import os
import json
import shutil

# 1. 원본 파일 및 대상 경로 설정
SOURCE_WEIGHTS = 'C:/Users/SSAFY/Desktop/14th/S14P11B101/MA/reid/weights/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth'
SAVE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "osnet_reid")

os.makedirs(SAVE_DIR, exist_ok=True)

# 2. 가중치 파일 복사 (이름을 단순화하여 관리 권장)
target_weights_name = "pytorch_model.bin"
shutil.copy(SOURCE_WEIGHTS, os.path.join(SAVE_DIR, target_weights_name))

# 3. 모델 설정(Config) 정보를 JSON으로 저장
# torchreid 로드시 필요한 핵심 정보를 기록합니다.
config = {
    "model_name": "osnet_x1_0",
    "image_size": [256, 128],
    "description": "OSNet trained on MSMT17 combineall",
    "weights_file": target_weights_name
}

with open(os.path.join(SAVE_DIR, "config.json"), "w", encoding="utf-8") as f:
    json.dump(config, f, indent=4)

print(f"✅ 모델 패키징 완료: {SAVE_DIR}")