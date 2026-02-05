import os
from ultralytics import YOLO

def initialize_model():
    # 1. 저장할 경로 설정
    target_dir = "models"
    target_path = os.path.join(target_dir, "model.pt")

    # 2. models 폴더가 없으면 생성
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
        print(f"Directory '{target_dir}' created.")

    # 3. 모델 불러오기 (해당 경로에 없으면 자동으로 다운로드 후 로드)
    print("Initializing YOLOv8n model...")
    model = YOLO("yolov8n.pt") 

    # 4. 지정된 경로로 모델 저장
    model.save(target_path)
    print(f"Model successfully saved to: {target_path}")

if __name__ == "__main__":
    initialize_model()
    