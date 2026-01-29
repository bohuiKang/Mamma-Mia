from sqlalchemy import select, case
from edge_ORM import db, Task
from edge_web import app

from ultralytics.models import YOLO
import torch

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
    with app.app_context():
        if task_type == "SEARCH" and task_id:
            Task.query.filter(
                Task.task_type == "SEARCH",
                Task.id != task_id
            ).delete()
        else:
            Task.query.filter(
                Task.task_type == task_type
            ).delete()
        db.session.commit()


if __name__ == "__main__":
    model = YOLO("models/model.pt")
    current_model_type = 'YOLO'
    while True: # AI 워커는 항시 작동을 가정함
        current_task = get_latest_pending_tasks_by_type()
        if current_task and current_task['task_type'] == 'RELOAD_MODEL':
            # YOLO 모델 리로드
            print("Reloading YOLO Model...")
            del model
            torch.cuda.empty_cache()
            
            model = YOLO("models/model.pt")
            current_model_type = 'YOLO'

            end_task("RELOAD_MODEL")
        elif current_task and current_task['task_type'] == 'SEARCH':
            # 이 과정에서 모델 코어를 VLM으로 사용할 예정이므로 모델 교체
            if current_model_type != 'VLM':
                del model
                torch.cuda.empty_cache()
                current_model_type = 'VLM'
            # 30프레임 정도 VLM 활용한 분석 가동. 약 1분 30초정도 탐색 예정
            pass
        elif current_task and current_task['task_type'] == 'TRAIN':
            # 훈련용으로 사용할 모델을 불러오기
            if current_model_type != 'YOLO':
                del model
                torch.cuda.empty_cache()
                model = YOLO("models/model.pt")
                current_model_type = 'YOLO'
            # 훈련 데이터 생성
            # 생성된 데이터를 바탕으로 훈련 가동
            # 전체적으로 약 2분 정도 소요 예정
            end_task("TRAIN")
        else:
            if current_model_type != 'YOLO':
                del model
                torch.cuda.empty_cache()
                model = YOLO("models/model.pt")
                current_model_type = 'YOLO'
            # 50프레임 정도 YOLO 라벨링 가동. 아마 1초 정도 소요되지 않을까?