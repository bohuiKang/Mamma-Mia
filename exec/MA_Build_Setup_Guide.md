# MA 폴더 빌드/설정 가이드

## 1. 개요 (Introduction)

*   `MA` 폴더는 중앙 AI 시스템의 워커 및 Ingest API 모듈을 포함하며, 엣지에서 수집된 데이터를 처리하여 AI 모델 추론을 수행하고 백엔드 전송을 수행하는 핵심 구성 요소입니다.
*   본 문서는 `MA` 폴더 내 애플리케이션의 성공적인 빌드, 설정 및 실행을 위한 지침을 제공합니다.

## 2. 전제 조건 (Prerequisites)

`MA` 애플리케이션을 설정하고 실행하기 전에 다음 소프트웨어 및 하드웨어 요구 사항을 충족해야 합니다.

*   **운영체제:**
    *   Windows 10/11
*   **하드웨어:**
    *   CPU: CPU 코어 16, 논리 프로세서 22 권장
    *   메모리: 최소 40GB 권장 64GB
    *   GPU:
        *   NVIDIA GPU 필수.
        *   CUDA 버전: CUDA 13.1
        *   cuDNN 버전: cuDNN 9.1.0
*   **소프트웨어:**
    *   Git: 버전 관리
    *   Conda: Anaconda 또는 Miniconda 설치 필수
    *   Redis Server: 로컬 Redis 서버 설치 필수 (redis_version 8.4.0)

## 3. 환경 설정 (Environment Setup)

### 3.1. 저장소 클론 (Clone Repository)

프로젝트 저장소를 로컬 시스템으로 클론합니다.

```bash
git clone https://lab.ssafy.com/s14-webmobile3-sub1/S14P11B101.git
cd S14P11B101/MA
```

### 3.2. Conda 가상 환경 생성 및 활성화

`MA/environment.yaml` 파일을 사용하여 Conda 가상 환경을 설정하고 활성화합니다.

```bash
conda env create -f environment.yaml
conda activate siglip
```

### 3.3. AI 모델 다운로드 및 설정

`models/` 디렉토리에 필요한 AI 모델 파일들을 준비해야 합니다.

*   **OSNet ReID 모델:**
    *   파일 이름: `pytorch_model.bin` (ReID 모델 가중치 파일)
    *   경로: `S14P11B101/models/osnet_reid/pytorch_model.bin`
    *   모델 파일 다운로드 방법 및 소스
    ```python
    import os
    from transformers import AutoModel, AutoTokenizer

    model_name = "google/siglip2-base-patch16-224"

    current_dir = os.path.dirname(os.path.abspath(__file__))
    save_path = os.path.join(current_dir, "models", "siglip2-base")

    model = AutoModel.from_pretrained(model_name)
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    model.save_pretrained(save_path)
    tokenizer.save_pretrained(save_path)
    ```
    ```bash
    pip install git+https://github.com/huggingface/transformers@v4.49.0-SigLIP-2
    ```
    
*   **SigLIP2-Base 모델:**
    *   폴더 이름: `siglip2-base` (SigLIP 모델 파일들이 포함된 폴더)
    *   경로: `S14P11B101/models/siglip2-base/`
    *   모델 파일 다운로드 방법 및 소스
    ```python
    import os
    from transformers import AutoModel, AutoTokenizer

    model_name = "google/siglip2-base-patch16-224"

    current_dir = os.path.dirname(os.path.abspath(__file__))
    save_path = os.path.join(current_dir, "models", "siglip2-base")

    model = AutoModel.from_pretrained(model_name)
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    model.save_pretrained(save_path)
    tokenizer.save_pretrained(save_path)
    ```
    ```bash
    pip install git+https://github.com/huggingface/transformers@v4.49.0-SigLIP-2
    ```

## 4. 애플리케이션 설정 (Application Configuration)

### 4.1. 환경 변수 설정

`MA` 애플리케이션은 `MA/config.py`를 통해 다양한 설정을 관리합니다. 이 설정 값들은 환경 변수 또는 `.env` 파일을 통해 주입될 수 있습니다. 프로젝트 루트 또는 `MA` 폴더에 `.env` 파일을 생성하여 관리하는 것을 권장합니다.

```ini
# .env 파일 예시
# --- Redis 설정 ---
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# --- 백엔드 통신 설정 ---
BACKEND_URL=http://3.36.97.125:8000
BACKEND_CALLBACK_ENDPOINT=/api/v1/search/callback 
BACKEND_COMPLETE_ENDPOINT=/api/v1/search/callback/complete 
BACKEND_TIMEOUT_SEC=10

# --- AI 모델 경로 설정 (models/ 폴더 기준) ---
SIGLIP_PATH=<SigLIP 모델 폴더의 절대 경로 또는 project_root/models/siglip2-base (환경변수에 절대경로 명시 권장)>
REID_WEIGHTS_PATH=<ReID 모델 가중치 파일의 절대 경로 또는 project_root/models/osnet_reid/pytorch_model.bin (환경변수에 절대경로 명시 권장)>
SIGLIP_THRESHOLD=0.3 # SigLIP 필터링 임계값 (운영 튜닝 값)

# --- Redis Stream 설정 (기본값 사용 권장) ---
STREAM_REALTIME=stream:event:realtime
STREAM_PAST=stream:event:past
STREAM_GROUP=ai_workers
STREAM_CONSUMER=worker-1
STREAM_AUTOCLAIM_IDLE_MS=10000 # 처리되지 않은 메시지 재처리 대기 시간 (밀리초)

# --- 워커 동작 설정 ---
MAX_RETRY=8 # 메시지 재시도 최대 횟수
DLQ_STREAM=stream:event:dead # Dead Letter Queue 스트림 이름
REALTIME_STREAM_RATIO=3 # Realtime 스트림에서 한 번에 읽을 메시지 수
PAST_STREAM_RATIO=1 # Past 스트림에서 한 번에 읽을 메시지 수
WORKER_TASK_TIMEOUT_SEC=60 # 단일 AI/백엔드 태스크 최대 허용 시간 (초)
EXECUTOR_MAX_WORKERS=30 # ThreadPoolExecutor의 최대 워커 수 (스레드 풀 크기)

# --- 추가 설정 ---
CLIP_REQUIRED=false # (true/false) 클립 비디오 필수 여부
```

### 4.2. Redis 서버 설정 확인

*   Linux (WSL2 x86_64)
*   port: 6379

## 5. 서비스 실행 (Running the Services)

Conda 환경이 활성화된 상태에서 각 서비스를 실행합니다.

### 5.1. Ingest API 실행

엣지 장비로부터 데이터(이미지, 비디오, 메타데이터)를 수신하는 API 서버입니다.

```bash
# 개발용 (코드 변경 시 자동 재시작)
uvicorn MA.ingest_api:app --host 0.0.0.0 --port 8001 --reload

# 프로덕션용 (안정적인 운영을 위해 Gunicorn 등 사용 권장)
python -m MA.ingest_api
```

### 5.2. AI 워커 실행

Redis Stream에서 작업을 가져와 AI 처리 후 백엔드로 전송하는 워커입니다.

```bash
# Conda 환경 활성화 상태에서
python -m MA.worker
```

### 5.3. 서비스 상태 확인

각 서비스가 정상적으로 실행되고 있는지 로그 출력 및 시스템 자원(CPU, 메모리, GPU) 모니터링을 통해 확인합니다.

## 6. 일반적인 트러블슈팅 (Common Troubleshooting)

### 6.1. "AI 워커가 멈춰요" 또는 "일부 데이터만 처리돼요"

*   **원인:** `ThreadPoolExecutor` 스레드 고갈, 특정 작업(AI 모델, 백엔드 전송)의 지연 또는 무한 대기, Redis 서버와의 통신 문제.
*   **해결:**
    1.  **AI 워커 로그 확인:** `[RUNNER_DEBUG]` 메시지를 포함한 워커의 상세 로그를 확인하여 어느 `await` 호출에서 멈추거나 타임아웃이 발생하는지 파악합니다.
    2.  **환경 변수 점검:** `WORKER_TASK_TIMEOUT_SEC`, `EXECUTOR_MAX_WORKERS`, `BACKEND_TIMEOUT_SEC` 등 관련 설정이 적절한지 확인합니다.
    3.  **Redis 서버 상태 점검:** `redis-cli MONITOR`, `XINFO STREAM <stream_name>` 명령을 통해 Redis 서버가 정상적으로 응답하는지, 특정 스트림에 문제가 없는지 확인합니다. 문제가 있을 경우 해당 스트림을 `DEL <stream_name>`으로 삭제 후 재시작을 고려합니다.

### 6.2. "백엔드 전송이 실패해요 (HTTP 403 Forbidden)"

*   **원인:** 워커가 백엔드로 전송하는 `search_id`와 인증 토큰(`auth_token`)이 백엔드 시스템의 세션/권한 관리 로직과 맞지 않음. (주로 엣지 장비에서 잘못된 `search_id`를 전송하는 문제)
*   **해결:**
    1.  **`ingest_api` 로그 확인:** `ingest_api`가 엣지로부터 받은 `meta_json` 내의 `search_id`가 무엇인지 확인합니다.
    2.  **엣지 장비 로직 점검:** 엣지 장비에서 이벤트를 생성할 때 `search_id`를 어떻게 가져오고 `meta_json`에 어떻게 포함시키는지, 특히 '중간' 이벤트와 '최종' 이벤트의 `search_id` 생성 로직이 올바른지 확인합니다. (`search_id` 갱신 지연이나 오류 가능성)
    3.  **`auth_token` 유효성:** 사용하는 `auth_token`이 백엔드에서 여전히 유효한지, 그리고 특정 `search_id`에 접근할 권한이 있는지 확인합니다.

---
```