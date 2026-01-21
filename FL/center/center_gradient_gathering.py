from ultralytics import YOLO
import torch

import numpy as np
import json, base64, pickle

def load_grads_from_json(json_path):
    """
    Base64로 인코딩된 JSON 파일을 읽어서 원래의 gradient 리스트로 복원합니다.
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # 1. Base64 문자열 추출
    encoded_grads = data["grads"]
    edge_id = data["edge_id"]
    n_samples = data["n_samples"]
    
    # 2. Base64 문자열 -> 바이너리(Bytes) 디코딩
    grads_binary = base64.b64decode(encoded_grads)
    
    # 3. 바이너리 -> 원래의 파이썬 객체(List of numpy arrays)로 변환
    restored_grads = pickle.loads(grads_binary)
    
    print(f"[{edge_id}]로부터 {n_samples}개의 샘플에 대한 Gradient를 복원했습니다.")
    return restored_grads, n_samples


def aggregate_grads_pure_sum(grad_list_per_edge, total_sample_count):
    """
    모든 엣지에서 온 '누적 합' Gradient를 단순히 다 더한 뒤,
    전체 샘플 수로 나누어 최종 평균 Gradient를 구합니다.
    """
    # 1. 결과용 리스트 초기화 (첫 번째 엣지 구조 복사)
    final_grads = [np.zeros_like(g) if g is not None else None for g in grad_list_per_edge[0]]

    # 2. 단순 합산 (이미 샘플 수가 반영된 누적합이므로)
    for grads in grad_list_per_edge:
        for i, g in enumerate(grads):
            if g is not None:
                final_grads[i] += g

    # 3. 전체 평균화 (총 샘플 수로 나누기)
    for i in range(len(final_grads)):
        if final_grads[i] is not None:
            final_grads[i] /= total_sample_count
                
    return final_grads


def update_server_model(model, final_grads, lr=0.01):
    """
    집계된 gradient를 모델에 주입하고 한 단계 업데이트합니다.
    """
    device = next(model.parameters()).device
    
    # 1. Optimizer 설정 (이미 있으면 그것을 사용)
    # YOLO 모델의 경우 파라미터 그룹이 나뉘어 있을 수 있으므로 단순하게 정의
    optimizer = torch.optim.SGD(model.parameters(), lr=lr)
    
    # 2. Gradient 주입
    # 모델의 파라미터와 final_grads의 순서가 일치해야 함
    model.zero_grad()
    for param, g in zip(model.parameters(), final_grads):
        if g is not None:
            # Numpy를 Tensor로 변환하여 해당 장치(GPU/CPU)로 보냄
            param.grad = torch.from_numpy(g).to(device)
        else:
            param.grad = None

    # 3. Optimizer Step (가중치 업데이트)
    optimizer.step()
    
    # 4. 사용한 Gradient 비우기
    optimizer.zero_grad()


if __name__ == "__main__":
    file_path = "../grad_example_b64.json"
    grads, samples = load_grads_from_json(file_path)
    grad_2, samples_2 = grads, 100
    final_grads = aggregate_grads_pure_sum([grads, grad_2], samples+samples_2)

    model = YOLO("yolov8n.pt")
    update_server_model(model.model, final_grads, lr=0.01)
    model.save("updated_model.pt")

