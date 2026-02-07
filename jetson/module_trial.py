from ai_worker import fetch_unsearched_video, save_json_path, fetch_search_targets, preprocess_data
from hw_ai.federated import infer_video_realtime, RealtimeVideoInferConfig, InferContext, infer_video_offline_from_jsonl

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

def search():
    search_id = -1
    print("[SEARCH] Starting/Resuming search")
    new_task_id = 1
    # 이 과정에서 모델 코어를 VLM으로 사용할 예정이므로 모델 교체
    while True:
        if search_id != new_task_id:
            search_target = fetch_search_targets(
                start_time="2026-02-05T22:29:33+09:00", 
                end_time="2026-02-05T22:30:35+09:00"
            ) # 리스트 마지막이 가장 최신 데이터

            print(search_target)
            
            if search_target:
                search_target = preprocess_data(search_target, InferContext())
                search_target.append("START")
                print("[SEARCH] YOLO 전처리 단계 종료.")

            search_id = new_task_id
            print('[SEARCH] search_target_loaded')
                
        if search_target:
            data = search_target.pop()
            if data == "START" and search_target:
                data = search_target.pop()
                print("poppop")
                print(infer_video_offline_from_jsonl(
                    uri=data['source_path'],
                    dets_jsonl=data['meta_json_path'],
                    seconds=12.0,
                    fps=10.0,
                    out_dir="outputs/events",
                    raw_text="",
                    complete = False if search_target else True,
                    priority=1,
                    upload_token="Bearer cyn490qu8r",
                    upload_endpoint="http://ai.mammamias.work/api/v1/ingest"
                )['upload'])

            else:
                print(False if search_target else True)
                print(infer_video_offline_from_jsonl(
                    uri=data['source_path'],
                    dets_jsonl=data['meta_json_path'],
                    seconds=12.0,
                    fps=10.0,
                    out_dir="outputs/events",
                    raw_text="",
                    complete = False if search_target else True,
                    priority=2,
                    upload_token="Bearer cyn490qu8r",
                    upload_endpoint="http://ai.mammamias.work/api/v1/ingest"
                )['upload'])

        else:
            search_id = -1
            print('[SEARCH] search ended')
            break

if __name__ == "__main__":
    train_logic()