from ai_worker import fetch_unsearched_video, save_json_path, end_task
from hw_ai.federated import infer_video_realtime, RealtimeVideoInferConfig, InferContext

import gc, os
from ultralytics.data import YOLODataset
from edge_fl_util import train_and_send
from hw_ai.detect.yolo_runner import YoloConfig


def realtime_search():
    search_target = fetch_unsearched_video()
    print(f"DEBUG: search_target = {search_target}")
    if search_target:
        print(f"DEBUG: search_target.source_path = {search_target.source_path}")
    cfg = RealtimeVideoInferConfig(weights="models/model.pt")
    if search_target and search_target.segment_end_ts_ms:
        data = infer_video_realtime(cfg, search_target.source_path)
        save_json_path(search_target, data['out_path'])


def train_logic():
    context = InferContext()
    context.get_yolo(YoloConfig(weights="models/model.pt"))

    data_info = {
        'train': os.path.join("output", "dataset", "images"),
        'val': os.path.join("output", "dataset", "images"),
        'nc': len(context._yolo.impl.model.names.copy()),
        'names': context._yolo.impl.model.names.copy()
    }
    dataset = YOLODataset(
        img_path=data_info['train'],
        data=data_info,
        augment=True,
        cache=False
    )

            # 생성된 데이터를 바탕으로 훈련 가동
            # 전체적으로 최대 6분 정도 소요 예정
    train_and_send(context._yolo.impl.model, dataset)
    del dataset
    gc.collect()

if __name__ == "__main__":
    train_logic()