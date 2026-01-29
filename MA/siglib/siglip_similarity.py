import torch
import time
from transformers import pipeline
from pathlib import Path

start_time = time.time()  # 시작 시간 기록



# 로컬 모델 경로
local_path = "C:/Users/SSAFY/Desktop/14th/S14P11B101/models/siglip2-base"

print(f"--- 로컬 모델 로딩 시작 ---")

try:
    # 1. 모델 설정
    classifier = pipeline(
        task="zero-shot-image-classification", 
        model=local_path, 
        device=0, 
        dtype=torch.bfloat16)

    # 2. 비교 대상 설정
    target_dir = Path("../../data/sig_test_images")
    candidate_labels = [
        "키 182cm 성인 남성, 검정 한문 프린팅이 된 흰색 반소매 티셔츠, 남색 긴바지, 보라색 운동화에 검정색 백팩을 착용함" # 한글
        # "An adult man wearing a white short-sleeved t-shirt with black Chinese character printing, navy long pants, purple sneakers, and a black backpack", # 영문
        # "a person in casual clothes", # 비슷한 대상 (대조군)
        # "a security guard in uniform" # 다른 대상 (대조군)
    ]

    # 3. 반복문 안에서 추론 실행
    for file_path in list(target_dir.glob("*.jpg")):
        if not file_path:
            print("⚠ 이미지 파일(.jpg)을 찾을 수 없습니다. 경로를 확인하세요.")

        print(f"현재 처리 중인 파일: {file_path.name}")

        results = classifier(str(file_path), candidate_labels=candidate_labels)

        # print(results)
        for res in results:
            print(f"Label: {res['label']}, Score: {res['score']:.4f}")
        print()
except Exception as e:
    print(f"❌ 예외가 발생했습니다: {e}")

end_time = time.time()    # 종료 시간 기록
execution_time = end_time - start_time
print(f"프로그램 실행 시간: {execution_time:.5f} 초")