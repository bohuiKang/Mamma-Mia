import requests

def update_model():
    # 1. http로 변경하고, 포트와 엔드포인트 명칭 확인
    url = 'http://edge2.mammamias.work/update_model'

    # 2. with 문을 사용하여 파일을 안전하게 열고 닫기 (메모리 관리)
    try:
        with open('updated_model.pt', 'rb') as f:
            files = {'model_file': f}  # 수신측 Flask의 key값('model_file')과 맞춤
            response = requests.post(url, files=files)

        # 3. 결과 출력
        print(f"상태 코드: {response.status_code}")
        print(f"응답 내용: {response.text}")

    except FileNotFoundError:
        print("에러: 'updated_model.pt' 파일이 현재 폴더에 없습니다.")
    except requests.exceptions.ConnectionError:
        print("에러: 엣지 서버(Flask)가 켜져 있는지 확인하세요.")


def start_train():
    # 1. http로 변경하고, 포트와 엔드포인트 명칭 확인
    url = 'http://edge2.mammamias.work/train' 

    # 2. with 문을 사용하여 파일을 안전하게 열고 닫기 (메모리 관리)
    try:
        response = requests.post(url, json={"mode": "fl_train"})

        # 3. 결과 출력
        print(f"상태 코드: {response.status_code}")
        print(f"응답 내용: {response.text}")

    except requests.exceptions.ConnectionError:
        print("에러: 엣지 서버(Flask)가 켜져 있는지 확인하세요.")


def start_search():
    # 1. http로 변경하고, 포트와 엔드포인트 명칭 확인
    url = 'http://edge2.mammamias.work/search' 

    # 2. with 문을 사용하여 파일을 안전하게 열고 닫기 (메모리 관리)
    data = {
        "search_id": "req-abc-123",
        "raw_text": "빨간 가방을 든 남자",
        "request_time": "2026-02-02T21:00:00",
        "search_start_time": "2026-02-02T15:00:00",
        "search_end_time": "2026-02-02T16:00:00",
        "cctv_id": "dummy-cctv"
    }

    try:
        response = requests.post(url, json=data)

        # 3. 결과 출력
        print(f"상태 코드: {response.status_code}")
        print(f"응답 내용: {response.text}")

    except requests.exceptions.ConnectionError:
        print("에러: 엣지 서버(Flask)가 켜져 있는지 확인하세요.")

if __name__ == "__main__":
    start_search()
    start_train()
