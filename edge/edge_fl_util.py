from ultralytics import YOLO
from ultralytics.utils.loss import v8DetectionLoss
from ultralytics.data.utils import check_det_dataset
from ultralytics.data.dataset import YOLODataset

import torch
import os
from torch.utils.data import DataLoader
from tqdm import tqdm
from types import SimpleNamespace
import pickle, json, base64
from datetime import datetime
import requests

"""
# 중요: 배치별 데이터 형식
batch['img']: (B, 3, H, W) 형태의 Float32 텐서
batch['bboxes']: 정규화된 (x, y, w, h) 좌표
batch['cls']: 클래스 인덱스
batch['batch_idx']: YOLOv8 손실 함수 특성상 각 박스가 어떤 이미지에 속하는지 알려주는 인덱스 (이게 조금 까다롭습니다.)
"""

"""
class FedEdgeDataset(Dataset):
    def __init__(self, root_dir="/tmp/edge_data"):
        self.root_dir = root_dir
        self.samples = []  # [(image_path, label_data), ...]
        if not os.path.exists(root_dir):
            os.makedirs(root_dir)

    def add_data(self, image, label):
        # 이미지는 디스크에 저장하고 경로만 메모리에 유지
        filename = f"{uuid.uuid4()}.jpg"
        filepath = os.path.join(self.root_dir, filename)
        
        # 이미지 저장 (디스크로 쓰기)
        cv2.imwrite(filepath, image)
        
        # 경로와 라벨만 메모리에 보관
        self.samples.append((filepath, label))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, label = self.samples[idx]
        
        # 요청받은 시점에만 디스크에서 읽기 (메모리 절약 핵심)
        image = cv2.imread(img_path)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # 전처리 로직 (Tensor 변환 등)
        # image_tensor = ... 
        
        return {"img": image_tensor, "label": label}

    def clear_disk(self):
        # 전송 완료 후 디스크 비우기
        for img_path, _ in self.samples:
            if os.path.exists(img_path):
                os.remove(img_path)
        self.samples = []
dataloader = DataLoader(dataset, batch_size=4)
"""

def get_grads(model, dataset):
    """
    이 함수는 각 기기에서 주어진 데이터셋을 이용해 훈련 과정을 통해 gradient를 추출합니다.
    
    :param model: YOLO의 현재 모델 상태를 불러와서 투입합니다.
    :param dataset: 데이터셋을 PyTorch 형식대로 만든 후 넣어줍니다. 이를 바탕으로 batch를 생성해 로컬로 훈련을 진행할 예정입니다.
    """
    # 훈련 모드
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(device)
    net = model.model.to(device)
    net.args = SimpleNamespace(box=7.5, cls=0.5, dfl=1.5)
    criterion = v8DetectionLoss(net)
    dataloader = DataLoader(dataset, batch_size=1, collate_fn=dataset.collate_fn)
    for param in net.parameters():
        param.requires_grad = True
    net.train()
    net.zero_grad()
    for batch in tqdm(dataloader):
        # 데이터 GPU로 보내기
        batch['img'] = batch['img'].to(device).float() / 255.0  # 정규화 포함
        for k in ['bboxes', 'cls', 'batch_idx']:
            batch[k] = batch[k].to(device)
        
        preds = net(batch['img'])
        loss, _ = criterion(preds, batch)
        if loss.ndim > 0:
            loss = loss.mean() 

        loss.backward()

    grads = []
    for param in net.parameters():
        if param.grad is not None:
            # detach(): 연산 그래프에서 분리
            # cpu(): GPU 메모리 점유 해제
            # numpy(): 전송하기 쉬운 형태로 변환 (혹은 클론된 텐서 유지)
            grads.append(param.grad.detach().cpu().numpy())
        else:
            # 미분값이 없는 레이어(드롭아웃 등)는 None이나 0으로 채워 순서를 맞춤
            grads.append(None)

    net.zero_grad()
    torch.cuda.empty_cache()
    return grads

def encode_grads(grads):
    grads_binary = pickle.dumps(grads)
    grads_base64 = base64.b64encode(grads_binary).decode('utf-8')
    return grads_base64


def train_and_send(model, dataset):
    grads = get_grads(model, dataset)

    if len(grads) != 184:
        print("invalid data printed")
        return

    # 3. JSON 데이터 구성
    data = {
        "edge_id": "jetson_node_01",
        "base_created_at": datetime.now().isoformat(),
        "base_version": "v1.0.0",
        "n_samples": len(dataset),
        "grads": encode_grads(grads)
    }

    # 4. 메인 서버에 request 시도
    SERVER_URL = "http://localhost:8000/collect-grads" # "http://fl.mammamias.work/collect-grads"
    try:
        # json 인자에 data를 넣으면 requests 라이브러리가 자동으로 
        # Content-Type: application/json 설정과 직렬화를 수행합니다.
        response = requests.post(SERVER_URL, json=data)
        
        if response.status_code == 200:
            print("성공: 그라디언트가 서버 DB에 안전하게 저장되었습니다.")
            print(f"서버 응답: {response.json()}")
        else:
            print(f"실패: 서버 에러 (상태 코드: {response.status_code})")
            print(f"상세 내용: {response.text}")

    except Exception as e:
        print(f"연결 실패: 서버와 통신할 수 없습니다. ({e})")

if __name__ == "__main__":
    model = YOLO("yolov8n.pt")
    data_info = {
        'train': os.path.join("output", "dataset", "images"),
        'val': os.path.join("output", "dataset", "images"),
        'nc': len(model.names.copy()),
        'names': model.names.copy()
    }
    dataset = YOLODataset(
        img_path=data_info['train'],
        data=data_info,
        augment=True,
        cache=False
    )
    model = YOLO("yolov8n.pt")
    # 2. Gradient 추출 및 전송
    train_and_send(model, dataset)