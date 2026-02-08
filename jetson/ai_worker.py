from sqlalchemy import select, case
from edge_ORM import db, Task, Segment
from edge_web import app

from ultralytics.data.utils import check_det_dataset
from ultralytics.data.dataset import YOLODataset
from pathlib import Path

import os
import gc
import time
from datetime import datetime
from typing import Optional, Dict, Any

from hw_ai.federated import infer_video_realtime, RealtimeVideoInferConfig, InferContext
from hw_ai.federated.offline_from_jsonl import infer_video_offline_from_jsonl
from hw_ai.detect.yolo_runner import YoloConfig
from edge_fl_util import train_and_send

def get_latest_pending_tasks_by_type() -> Optional[Dict[str, Any]]:
    # 현재 필요한 작업이 무엇인지 확인하는 함수
    with app.app_context():
        # 2. 우선순위 정의 (RELOAD_MODEL > SEARCH > TRAIN)
        priority_order = case(
            (Task.task_type == 'RELOAD_MODEL', 1),
            (Task.task_type == 'SEARCH', 2),
            (Task.task_type == 'TRAIN', 3),
            else_=4
        )

        # 3. 가장 우선순위가 높은 PENDING 태스크 하나만 가져오기
        stmt = (
            select(Task)
            .where(Task.status.in_(['PENDING', 'WORKING']))
            .order_by(priority_order, Task.created_at.desc())
            .limit(1)
        )
            
        # scalar()는 결과가 없으면 None을 반환합니다.
        task = db.session.execute(stmt).scalar()
        if not task:
            return task
        
        task_dict = task.__dict__.copy()
        task_dict.pop('_sa_instance_state', None)
        task_dict['payload'] = task.get_payload_dict().copy()
        return task_dict


def end_task(task_type: str, task_id: Optional[int]=None):
    # 한번에 하나의 요청만 처리할 수 있는 특성상, 그리고 공간의 효율상 데이터베이스에서 지우는 방식으로 구현
    with app.app_context():
        if task_type == "SEARCH" and task_id is not None:
            Task.query.filter(
                Task.task_type == "SEARCH",
                Task.id != task_id
            ).delete()
        else:
            Task.query.filter(
                Task.task_type == task_type
            ).delete()
        db.session.commit()


def fetch_unsearched_video() -> Optional[Segment]:
    with app.app_context():
        target_segment = Segment.query.filter(
            Segment.meta_json_path == None,
            Segment.deleted_at_ms == None,
            Segment.segment_end_ts_ms != None
        ).order_by(Segment.segment_start_ts_ms.asc()).first()

    return target_segment


def save_json_path(yolo_target: Segment, path: str) -> None:
    with app.app_context():
        # DB 세션에서 객체를 다시 가져오거나 merge해서 업데이트
        target_record = Segment.query.get(yolo_target.id)
        if target_record:
            target_record.meta_json_path = path
            db.session.commit()

def end_search(add_working: bool = False):
    with app.app_context():
        # 1. 가장 최신 SEARCH 태스크 하나를 찾음
        latest_task = Task.query.filter(Task.task_type == "SEARCH")\
                                .order_by(Task.created_at.desc())\
                                .first()

        if latest_task:
            # 기준이 되는 최신 태스크의 생성 시간
            latest_time = latest_task.created_at

            if add_working:
                # [CASE A] 새로운 작업 시작: 현재 최신 태스크보다 '먼저(과거에)' 생성된 것들만 삭제
                Task.query.filter(
                    Task.task_type == "SEARCH",
                    Task.created_at < latest_time
                ).delete()
                
                # 현재 잡은 태스크 상태 변경
                latest_task.status = 'WORKING'
                
            else:
                # [CASE B] 종료 시점
                if latest_task.status == 'WORKING':
                    # 현재 WORKING인 것(포함 그 이전 것)들 모두 청소
                    Task.query.filter(
                        Task.task_type == "SEARCH",
                        Task.created_at <= latest_time
                    ).delete()
                else:
                    # 그 외의 경우(이미 대기 중인 것들이 있다면) 과거 것만 정리
                    Task.query.filter(
                        Task.task_type == "SEARCH",
                        Task.created_at < latest_time
                    ).delete()

            db.session.commit()


def fetch_search_targets(start_time, end_time):
    """
    지정된 시간 범위 내의 비디오 세그먼트 리스트를 반환합니다.
    start_time, end_time은 밀리초(ms) 단위 epoch time을 가정합니다.
    """
    if start_time is not None and end_time is not None:
        st_dt = datetime.fromisoformat(start_time.replace('Z', ''))
        et_dt = datetime.fromisoformat(end_time.replace('Z', ''))

        # 2. datetime을 밀리초(ms) 단위 타임스탬프로 변환 (DB 저장 형식)
        st_ms = int(st_dt.timestamp() * 1000)
        et_ms = int(et_dt.timestamp() * 1000)

        with app.app_context():
            # 1. 조건 필터링
            # - 시작 시간이 범위 내에 있거나
            # - 삭제되지 않은 데이터여야 함
            segments = (
            Segment.query.with_entities(
                Segment.source_path,
                Segment.meta_json_path,
                Segment.segment_start_ts_ms,  # 추가
                Segment.segment_end_ts_ms
            )
            .filter(
                Segment.segment_end_ts_ms >= st_ms,
                Segment.segment_start_ts_ms <= et_ms,
                Segment.deleted_at_ms == None
            )
            .order_by(Segment.segment_start_ts_ms.asc())
            .all()
        )

        # 결과 변환 (이미 필요한 필드만 왔으므로 pop이 필요 없음)
        results = [
            {
                "source_path": s.source_path, 
                "meta_json_path": s.meta_json_path,
                "start_ms": s.segment_start_ts_ms,
                "end_ms": s.segment_end_ts_ms
            } 
            for s in segments
        ]
        
        return results
        
    else:
        print("[SEARCH] Invalid Start time or end time")
        return []
    

def preprocess_data(search_target, context):
    idx = len(search_target) - 1
    needs_yolo_processing = True  # 순회를 계속할지 결정하는 플래그

    while idx >= 0 and needs_yolo_processing:
        target = search_target[idx]
        # 2. meta_json_path 존재 여부 확인
        # None이거나 비어있다면(분석이 안 된 상태라면)
        if not target.get('meta_json_path'):
            print(f" -> [{idx}] 미분석 세그먼트 발견: {target['source_path']}")
                                
            # 오프라인 YOLO 추론 실행 (이전 저장 로직 활용)
            # 이 안에서 jsonl 생성 및 DB 업데이트가 일어난다고 가정
            new_path = infer_video_realtime(RealtimeVideoInferConfig(weights="models/model.pt"), target['source_path'], ctx=context)
                                
            if new_path:
                target['meta_json_path'] = new_path['out_path']
                print(f"    - 분석 완료: {new_path['out_path']}")
            else:
                print(f"    - 분석 실패. 다음으로 넘어감.")
                                
            idx -= 1 # 다음(이전 시간대) 세그먼트로 이동
        else:
            # 3. 이미 분석된 데이터를 만난 경우
            print(f" -> [{idx}] 이미 분석된 데이터 존재. 최신성 확보됨.")
            needs_yolo_processing = False # 플래그를 꺼서 while문 탈출

    context.close()
    return search_target


if __name__ == "__main__":
    cfg = RealtimeVideoInferConfig(weights="models/model.pt")
    context = InferContext()
    context.get_yolo(YoloConfig(weights="models/model.pt"))
    current_model_type = 'YOLO'
    search_id = -1
    search_target = []
    while True: # AI 워커는 항시 작동을 가정함
        current_task = get_latest_pending_tasks_by_type()
        if current_task and current_task['task_type'] == 'RELOAD_MODEL':
            # YOLO 모델 리로드
            print("[RELOAD] Reloading YOLO Model...")
            context.close()
            cfg = RealtimeVideoInferConfig(weights="models/model.pt")
            context.get_yolo(YoloConfig(weights="models/model.pt"))
            current_model_type = 'YOLO'

            end_task("RELOAD_MODEL")
            print("[RELOAD] Successfully reloaded YOLO Model")

        elif current_task and current_task['task_type'] == 'SEARCH':
            """
            추가 구현 필요 내용
            1. infer_video_offline_from_jsonl 가져오기
            """
            print("[SEARCH] Starting/Resuming search")
            new_task_id = current_task['id']
            # 이 과정에서 모델 코어를 VLM으로 사용할 예정이므로 모델 교체
            if current_model_type != 'VLM' or search_id != new_task_id: # 현재 검색 대상은 payload에서 가져올 예정
                context.close()
                current_model_type = 'VLM'

                if search_id != new_task_id:
                    search_target = fetch_search_targets(
                        start_time=current_task['payload'].get('search_start_time', None), 
                        end_time=current_task['payload'].get('search_end_time', None)
                    ) # 리스트 마지막이 가장 최신 데이터
                    # 전체 데이터 확인하면서 YOLO 돌리지 않은 데이터 확인, 있으면 미리 YOLO 사용
                    if search_target:
                        search_target = preprocess_data(search_target, context)
                        search_target.append("START")
                        current_model_type = 'VLM'
                        print("[SEARCH] YOLO 전처리 단계 종료.")

                    end_search(add_working=True)
                    search_id = new_task_id
                    print('[SEARCH] search_target_loaded')
            
            if search_target:
                data = search_target.pop()
                if data == "START" and search_target:
                    data = search_target.pop()
                    print(infer_video_offline_from_jsonl(
                        uri=data['source_path'],
                        dets_jsonl=data['meta_json_path'],
                        seconds=12.0,
                        fps=10.0,
                        out_dir="outputs/events",
                        raw_text=current_task['payload']['raw_text'],
                        cctv_id=current_task['payload']['cctv_id'],
                        search_id=current_task['payload']['search_id'],
                        complete=False if search_target else True,
                        priority=1,
                        headers=current_task.get('headers'),
                        upload_token=current_task['headers'],
                        upload_endpoint="http://ai.mammamias.work/api/v1/ingest",
                        event_id=len(search_target)
                    )['upload'])

                else:
                    print(infer_video_offline_from_jsonl(
                        uri=data['source_path'],
                        dets_jsonl=data['meta_json_path'],
                        seconds=12.0,
                        fps=10.0,
                        out_dir="outputs/events",
                        raw_text=current_task['payload']['raw_text'],
                        cctv_id=current_task['payload']['cctv_id'],
                        search_id=current_task['payload']['search_id'],
                        complete = False if search_target else True,
                        priority=2,
                        headers=current_task.get('headers'),
                        upload_token=current_task['headers'],
                        upload_endpoint="http://ai.mammamias.work/api/v1/ingest",
                        event_id=len(search_target)
                    )['upload'])

            else:
                end_search(add_working=False)
                search_id = -1
                print('[SEARCH] search ended')

        elif current_task and current_task['task_type'] == 'TRAIN':
            """
            추가 필요 내용
            1. 데이터 생성 및 저장 방식 hw_ai에서 고치기
            2. 그 데이터 생성 폴더를 지칭하도록 train 및 val 고치기
            """
            if current_model_type != 'YOLO':
                context.close()
                cfg = RealtimeVideoInferConfig(weights="models/model.pt")
                context.get_yolo(YoloConfig(weights="models/model.pt"))
                current_model_type = 'YOLO'
            # 훈련 데이터 생성
            # 생성된 데이터를 바탕으로 훈련 가동
            # 전체적으로 최대 6분 정도 소요 예정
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
            end_task("TRAIN")
            del dataset
            context.close()
            context.get_yolo(YoloConfig(weights="models/model.pt"))
            gc.collect()

        else: # 일반 YOLO
            if current_model_type != 'YOLO': 
                context.close()
                cfg = RealtimeVideoInferConfig(weights="models/model.pt")
                current_model_type = 'YOLO'
            yolo_target = fetch_unsearched_video()
            if yolo_target and yolo_target.segment_end_ts_ms:
                data = infer_video_realtime(cfg, yolo_target.source_path, ctx=context, out_path=Path(f"outputs/fed_results/{yolo_target.segment_end_ts_ms}/realtime.jsonl"))
                save_json_path(yolo_target, data['out_path'])
            else:
                time.sleep(10)
