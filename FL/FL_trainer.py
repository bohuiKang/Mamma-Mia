from ultralytics import YOLO
import torch
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from typing import List

from datetime import datetime
import numpy as np
import json, base64, pickle
from sqlmodel import select, func
from ORM_model import GradientPool, get_session

def get_gradients_by_version_and_time(session, version, target_time):
    """
    특정 버전과 정확한 생성 시간을 가진 그라디언트 리스트를 반환합니다.
    """
    # 1. 쿼리 생성
    statement = select(GradientPool).where(
        GradientPool.base_version == version,
        func.date(GradientPool.base_created_at) == target_time.date()
    )
    results = session.exec(statement).all()
    return results


def restore_grads_from_object(grad_pool_obj):
    grads_binary = grad_pool_obj.grad_binary
    n_samples = grad_pool_obj.n_samples
    
    # 2. 바이너리(Bytes) -> 원래의 파이썬 객체(List of numpy arrays)로 변환
    # DB에서 가져온 데이터가 이미 bytes 타입이면 바로 loads 가능
    restored_grads = pickle.loads(grads_binary)
    
    return restored_grads, n_samples


def aggregate_grads_pure_sum(grad_list_per_edge, total_sample_count):
    """
    모든 엣지에서 온 '누적 합' Gradient를 단순히 다 더한 뒤,
    전체 샘플 수로 나누어 최종 평균 Gradient를 구합니다.
    """
    if not grad_list_per_edge:
        return None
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


def train(version='v1.0.0', target_time=datetime(2026, 2, 6), model_path="global_models/updated_model.pt"):
    db = get_session()
    session = next(db)
    data = get_gradients_by_version_and_time(session, version=version, target_time=target_time)
    grads = []
    sample_sum = 0
    for item in data:
        restored_grads, n_samples = restore_grads_from_object(item)
        grads.append(restored_grads)
        sample_sum += n_samples
    for i in grads:
        print(len(i))
    final_grads = aggregate_grads_pure_sum(grads, sample_sum)
    if final_grads:
        model = YOLO(model_path)
        update_server_model(model.model, final_grads, lr=0.01)
        model.save("global_models/updated_model.pt")
        print("training finished")
    
if __name__ == "__main__":
    train()