# MAMMA-MIA API 명세서 (v1.2)

본 문서는 MAMMA-MIA 시스템의 백엔드(FastAPI)와 인공지능 엔진(Main AI, Edge AI) 간의 인터페이스 및 프론트엔드 통신 규격을 정의합니다.

---

## 1. 인증 및 보안 (Authentication)

모든 API 호출은 `Authorization: Bearer {access_token}` 헤더를 포함해야 합니다 (로그인/콜백 제외).

### 1.1 로그인
- **URL**: `POST /api/v1/auth/login`
- **Request Body**:
  ```json
  {
    "username": "admin",
    "password": "password123"
  }
  ```
- **Response**: `200 OK` (JWT 토큰 반환)

---

## 2. 탐색 세션 (Search Session)

### 2.1 탐색 시작 (Start Search)
프론트엔드에서 탐색을 시작할 때 호출합니다. 백엔드는 이를 수신하여 AI 엔진에 명령을 전달합니다.

- **URL**: `POST /api/v1/search/start`
- **Request Body**:
  ```json
  {
    "search_id": "search-uuid-1234",
    "search_params": {
      "raw_text": "파란색 티셔츠를 입은 아이",
      "time_range": {
        "search_start_time": "2026-02-02T10:00:00",
        "search_end_time": "2026-02-02T21:30:00"
      },
      "cctv_ids": ["CAM01", "CAM02"]
    }
  }
  ```

### 2.2 탐색 중단 (Stop Search)
- **URL**: `POST /api/v1/search/stop`
- **Body**: `{"search_id": "string"}`

---

## 3. AI 엔진 연동 규격 (AI Engine Collaboration)

### 3.1 실시간/과거 후보군 콜백 (AI Callback)
AI 엔진이 분석 중 객체를 발견했을 때 백엔드에 결과를 전송합니다. **파일(이미지, 영상)과 메타데이터를 함께 전송**해야 합니다.

- **URL**: `POST /api/v1/search/callback`
- **Content-Type**: `multipart/form-data`
- **Form Fields**:
    - `data`: (String, JSON) 아래 구조의 메타데이터 문자열
    - `image_file`: (File) 발견 시점의 스크린샷 (.jpg)
    - `video_file`: (File) 전후 상황을 담은 클립 (.mp4)

- **`data` 내 JSON 구조**:
  ```json
  {
    "priority": 1, 
    "search_id": "search-uuid-1234",
    "cctv_id": "CAM01",
    "event_uid": "evt-unique-001",
    "siglip_score": 0.985,
    "duration_sec": 12.0,
    "clip_start_time": "2026-02-02T14:29:55",
    "clip_end_time": "2026-02-02T14:30:07"
  }
  ```
    - `priority`: 1 (실시간 구간), 2 (과거 기록 구간)
    - `siglip_score`: 분석 유사도 점수 (0.0 ~ 1.0)
    - `event_uid`: 파일명과 매칭되는 고유 ID

### 3.2 파일 저장 규칙
백엔드는 콜백 수신 시 파일을 아래 경로에 자동으로 저장합니다:
- **이미지**: `storage/candidates/{search_id}/images/{event_uid}.jpg`
- **영상**: `storage/candidates/{search_id}/clips/{event_uid}.mp4`

### 3.3 탐색 종료 알림 (Search Completion)
AI 엔진이 해당 세션의 모든 분석(과거 및 실시간)을 마쳤을 때 호출합니다. 백엔드는 이를 수신하여 프론트엔드에 정렬 트리거를 보냅니다.

- **URL**: `POST /api/v1/search/callback/complete`
- **Content-Type**: `application/json`
- **Request Body**:
  ```json
  {
    "data": {
      "search_id": "search-uuid-1234",
      "cctv_id": "CAM01"
    }
  }
  ```

---

## 4. 실시간 알림 (WebSocket)

프론트엔드는 AI의 실시간 발견 정보를 즉시 수신하기 위해 WebSocket을 연결합니다.

- **Endpoint**: `ws://{host}:8000/api/v1/search/ws`
- **수신 데이터 (JSON)**:
  ```json
  {
    "type": "new_candidate",
    "priority": 1,
    "search_id": "...",
    "candidate": {
      "id": "event_uid",
      "dbId": 123,
      "cameraId": "CAM01",
      "seen_at": "...",
      "similarity": 0.985,
      "thumbnailUrl": "/storage/...",
      "videoUrl": "/storage/...",
      "duration": 12.0
    }
  }
  ```

---

## 5. 결과 조회 (Query Results)

### 5.1 탐색 결과 리스트 조회
- **URL**: `GET /api/v1/search/candidates/{search_id}`
- **Response**: `List[CandidateRead]` (CCTV 정보 및 이미지, 클립 경로 포함)

### 5.2 유사 객체(동선) 검색
- **URL**: `GET /api/v1/search/candidates/similarity/{candidate_id}`
- **설명**: 특정 후보군과 유사한 객체들의 동선을 백엔드에서 직접 검색하여 반환합니다.
- **파라미터**: 
    - `candidate_id` (integer): 기준이 되는 후보군의 데이터베이스 ID
- **검색 방식**: 
    - **PostgreSQL + pgvector**를 사용하여 백엔드에서 벡터 유사도 검색을 수행합니다.
    - **코사인 유사도(cosine distance)** 기반으로 가장 유사한 10개의 후보를 반환합니다.
    - 벡터 데이터가 없는 경우 `siglip_score` 기준으로 폴백합니다.
- **응답**: `List[CandidateRead]` (유사도 순으로 정렬된 후보군 리스트)

---

## 6. 관리자 및 CCTV 관리

### 6.1 CCTV 목록 조회/등록
- `GET /api/v1/cctv/`
- `POST /api/v1/cctv/` (관리자 권한 필요)

### 6.2 감사 로그 (Audit Logs)
- `GET /api/v1/audit/` (관리자 권한 필요)
