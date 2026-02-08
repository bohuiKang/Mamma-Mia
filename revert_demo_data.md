# 데모 데이터 설정 원복 가이드 (Recovery Guide)

시연용으로 설정된 데모 데이터 생성 로직을 나중에 다시 원래대로(개발 환경에서만 동작하도록) 되돌리려면 다음 단계를 수행하세요.

## 1. 백엔드 코드 수정 (`backend/FastAPI/api/v1/endpoints/search.py`)

### 가. 탐색 시작 시 데모 로직 조건부 실행 복구
`start_search` 함수(약 140라인 부근)에서 `ENV` 체크 로직을 다시 추가합니다.

**현재 상태:**
```python
# [테스트/시연용 데모 로직] 시연을 위해 항상 가짜 데이터를 실시간처럼 쏴줍니다. (기본값: 상시 활성화)
background_tasks.add_task(run_demo_search, request.search_id)
```

**수정 후 (원복):**
```python
# [테스트용 데모 로직] development 환경인 경우 가짜 데이터를 실시간처럼 쏴줍니다.
if os.getenv("ENV", "development").lower() == "development":
    background_tasks.add_task(run_demo_search, request.search_id)
```

### 나. `run_demo_search` 함수 내 환경 체크 복구
`run_demo_search` 함수 초입(약 180라인 부근)에 있는 `ENV` 체크 주석을 해제하고 로직을 활성화합니다.

**현재 상태:**
```python
# logger.info(f"[Demo] ENV Check: production에서도 시연을 위해 데모 데이터를 생성합니다.")
```

**수정 후 (원복):**
```python
ENV = os.getenv("ENV", "development").lower()
if ENV == "production":
    return
```

### 다. 데모 데이터 아이템 목록 수정
`demo_items` 리스트를 원래의 테스트용 데이터로 변경하거나, 더 이상 필요 없으면 리스트를 비웁니다.

## 2. 데이터베이스 리셋 (선택 사항)
시연 중에 생성된 데모 데이터들을 깔끔하게 지우고 싶다면 다음 명령어를 실행하여 DB를 초기화할 수 있습니다. (주의: 모든 실제 데이터도 삭제됩니다.)

```powershell
cd backend/FastAPI
python scripts/reset_db.py
```

## 3. 요약
현재 적용된 시연용 설정은 다음과 같습니다:
- **상시 활성화**: `ENV` 설정에 관계없이 탐색 시작 시 데모 데이터 5개가 생성됩니다.
- **데이터 성격**: 5개 모두 **과거 후보군(Past)**으로 생성됩니다.
- **날짜 및 시간**: **2026년 2월 8일 오후 3시~4시** 사이로 고정되어 기록됩니다.
- **CCTV ID**: 배포 서버 규격에 맞춰 **`CAM-001`**, **`CAM-002`**로 매핑됩니다.
- **유사도 점수**: 시연 시나리오에 맞춰 **81%, 65%, 42%, 38%, 35%**로 고정됩니다.
- **벡터 검색 지원**: 모든 데이터에 랜덤 벡터값이 부여되어, 상세 보기의 **유사도 목록**에 정상 노출됩니다.
- **파일 경로**: `storage/candidates/template` 폴더의 최신 PNG/MP4 파일을 사용합니다.
