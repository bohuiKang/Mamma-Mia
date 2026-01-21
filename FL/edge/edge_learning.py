from ultralytics import YOLO
from ultralytics.utils.loss import v8DetectionLoss
from ultralytics.data.utils import check_det_dataset
from ultralytics.data.dataset import YOLODataset
from ultralytics.utils import IterableSimpleNamespace

import torch
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm
from types import SimpleNamespace

data_info = check_det_dataset('coco128.yaml')
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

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

dataset = YOLODataset(
    img_path=data_info['train'],
    data=data_info,
    augment=True,  # 3번 전략(Consistency) 테스트 시 True로 설정 가능
    cache=False    # 메모리 절약을 위해 False 권장
)
dataloader = DataLoader(dataset, batch_size=4, collate_fn=dataset.collate_fn)

# 훈련 모드
model = YOLO('yolov8n.pt')
net = model.model.to(device)
net.args = SimpleNamespace(box=7.5, cls=0.5, dfl=1.5)
criterion = v8DetectionLoss(net)
print(net.args)
print(criterion.hyp)
print(criterion.hyp.box)

for param in net.parameters():
    param.requires_grad = True
net.train()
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

for i in net.parameters():
    print(i.grad)