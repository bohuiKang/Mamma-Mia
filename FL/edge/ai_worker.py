from sqlalchemy import select, case
from edge_ORM import db, Task, Segment
from edge_web import app

from ultralytics.models import YOLO
from ultralytics.data.utils import check_det_dataset
from ultralytics.data.dataset import YOLODataset
import torch
import gc
import time

from ...hw_ai.federated import infer_video_offline_from_jsonl, infer_video_realtime, OfflineVideoInferConfig, RealtimeVideoInferConfig, InferContext
from edge_fl_util import train_and_send

def get_latest_pending_tasks_by_type():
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
            .where(Task.status == 'PENDING')
            .order_by(priority_order, Task.created_at.asc())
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


def end_task(task_type, task_id=None):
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


def fetch_unsearched_video():
    with app.app_context():
        target_segment = Segment.query.filter(
            Segment.json_file_path == None,
            Segment.deleted_at_ms == None
        ).order_by(Segment.start_ts_ms.asc()).first()

    return target_segment


def save_json_path(yolo_target, path):
    with app.app_context():
        # DB 세션에서 객체를 다시 가져오거나 merge해서 업데이트
        target_record = Segment.query.get(yolo_target.id)
        target_record.json_file_path = path
        db.session.commit()

def end_search(add_pending: bool=False):
    with app.app_context():
        # 1. 가장 최신 SEARCH 태스크 하나를 찾음
        latest_task = Task.query.filter(Task.task_type == "SEARCH")\
                                .order_by(Task.created_at.desc())\
                                .first()

        if latest_task:
            if add_pending:
                Task.query.filter(
                    Task.task_type == "SEARCH", 
                    Task.id != latest_task.id
                ).delete()
                latest_task.status = 'PENDING'
            else:
                if latest_task.status == 'PENDING':
                    # 가장 최신 것도 PENDING이라면 어차피 지금 다 처리된 상태이므로 전체 삭제
                    Task.query.filter(Task.task_type == "SEARCH").delete()

                else:
                    Task.query.filter(
                        Task.task_type == "SEARCH", 
                        Task.id != latest_task.id
                    ).delete()
        
        db.session.commit()


def fetch_search_targets(start_time, end_time):
    """
    지정된 시간 범위 내의 비디오 세그먼트 리스트를 반환합니다.
    start_time, end_time은 밀리초(ms) 단위 epoch time을 가정합니다.
    """
    with app.app_context():
        # 1. 조건 필터링
        # - 시작 시간이 범위 내에 있거나
        # - 삭제되지 않은 데이터여야 함
        stmt = (
            Segment.query.filter(
                Segment.start_ts_ms >= start_time,
                Segment.start_ts_ms <= end_time,
                Segment.deleted_at_ms == None
            )
            .order_by(Segment.start_ts_ms.asc()) # 시간순 정렬
        )
        
        segments = stmt.all()
        
        # 2. 로깅 (디버깅용)
        print(f"📂 Found {len(segments)} segments between {start_time} and {end_time}")
        
        # 3. 객체 리스트 반환 
        # (주의: 세션이 닫히면 lazy loading이 안 될 수 있으므로 필요한 정보는 미리 로드)
        return segments


if __name__ == "__main__":
        cfg = RealtimeVideoInferConfig(weights="models/model.pt")
        context = InferContext()
        current_model_type = 'YOLO'
        search_id = -1
        search_target = []
    # while True: # AI 워커는 항시 작동을 가정함
        current_task = get_latest_pending_tasks_by_type()
        if current_task and current_task['task_type'] == 'RELOAD_MODEL': # 리로드 작업: 완료
            # YOLO 모델 리로드
            print("Reloading YOLO Model...")
            context.close()
            cfg = RealtimeVideoInferConfig(weights="models/model.pt")
            current_model_type = 'YOLO'

            end_task("RELOAD_MODEL")

        elif current_task and current_task['task_type'] == 'SEARCH': # 서치 컨트롤하는 로직이 필요하여 구현중입니다.
            new_task_id = current_task['id']
            # 이 과정에서 모델 코어를 VLM으로 사용할 예정이므로 모델 교체
            if current_model_type != 'VLM' or search_id != new_task_id: # 현재 검색 대상은 payload에서 가져올 예정
                context.close()
                
                if search_id != new_task_id:
                    start_time = current_task['payload']['start_time']
                    end_time = current_task['payload']['end_time']
                    search_target = fetch_search_targets(start_time, end_time) # 여기서 가장 최신 데이터가 분석 안되어 있을 경우 YOLO를 한번 돌려주자.
                    end_search(add_pending=True)
                    search_id = new_task_id
            
            if search_target:
                infer_video_offline_from_jsonl()
                search_target.pop(0)

            if not search_target:
                end_search(add_pending=False)
                search_id = -1

        elif current_task and current_task['task_type'] == 'TRAIN': # 훈련 컨트롤 작업: 데이터셋 뽑는 과정이 필요하여 구현중입니다.
            # 훈련용으로 사용할 모델을 불러오기
            if current_model_type != 'YOLO':
                context.close()
                cfg = RealtimeVideoInferConfig(weights="models/model.pt")
                current_model_type = 'YOLO'
            # 훈련 데이터 생성
            # 생성된 데이터를 바탕으로 훈련 가동
            # 전체적으로 약 2분 정도 소요 예정
            # 현재 작성된 코드는 임시 코드로, 나중에 로컬 파일을 이용한 데이터셋 생성기를 구현할 예정
            data_info = check_det_dataset('coco128.yaml')
            dataset = YOLODataset(
                img_path=data_info['train'],
                data=data_info,
                augment=True,
                cache=False
            )
            model = YOLO("yolov8n.pt") # config 내 정의되어 있는 모델로 바꿀 예정

            # 2. Gradient 추출 및 전송
            train_and_send(model, dataset)
            end_task("TRAIN")

        else: # 일반 YOLO
            if current_model_type != 'YOLO': 
                context.close()
                cfg = RealtimeVideoInferConfig(weights="models/model.pt")
                current_model_type = 'YOLO'
            yolo_target = fetch_unsearched_video()
            if yolo_target:
                data = infer_video_realtime(cfg, yolo_target.segment_path, ctx=context)
                save_json_path(yolo_target, data['out_path'])
            else:
                time.sleep(10)