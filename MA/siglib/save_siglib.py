import os
from transformers import AutoModel, AutoTokenizer

model_name = "google/siglip2-base-patch16-224"

# 현재 파일(save_siglib.py)의 위치를 기준으로 models 폴더 생성
current_dir = os.path.dirname(os.path.abspath(__file__))
save_path = os.path.join(current_dir, "models", "siglip2-base")

# 폴더가 없으면 생성
if not os.path.exists(save_path):
    os.makedirs(save_path)

# 저장
model = AutoModel.from_pretrained(model_name)
tokenizer = AutoTokenizer.from_pretrained(model_name)

model.save_pretrained(save_path)
tokenizer.save_pretrained(save_path)

print(f"✅ 모델 저장 완료: {save_path}")


'''# 저장된 파일 불러와 사용
from transformers import pipeline

# 모델 이름 대신 '폴더 경로'를 넣습니다.
local_path = "./my_local_siglip2"

pipe = pipeline(
    task="zero-shot-image-classification", 
    model=local_path, 
    device=0
)'''