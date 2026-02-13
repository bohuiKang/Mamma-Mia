# MAMMA-MIA API 명세서 (v2.0)

본 문서는 MAMMA-MIA 시스템의 백엔드(FastAPI)와 인공지능 엔진(Main AI, Edge AI) 간의 인터페이스 및 프론트엔드 통신 규격을 정의합니다.

---

#### 1. 개요
*   **Base URL**: `/api/v1`
*   **인증**: JWT (JSON Web Token), `Authorization: Bearer <token>` 헤더 사용
*   **정적 파일 경로**: `/storage` (이미지, 클립 접근용)

---

#### 2. 인증 API (`/api/v1/auth`)

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/login` | 사용자 이름과 비밀번호로 로그인 및 JWT 토큰 발급 | 없음 | `LoginRequest` | `Token` |

**응답 예시 (Token):**
```json
{
  "access_token": "eyJhbG...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "username": "admin",
    "roles": ["admin", "operator"],
    "status": "active",
    "is_active": true
  }
}
```

---

#### 3. 관리자 및 시스템 API

##### 3-1. 사용자 관리 (`/api/v1/admin`)
| Method | Endpoint | 설명 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/users` | 전체 사용자 목록 조회 | - | `List[AdminUserRead]` |
| `POST` | `/users` | 새로운 사용자 생성 | `AdminUserCreate` | `AdminUserRead` |
| `PATCH` | `/users/{user_id}` | 사용자 정보 수정 | `AdminUserUpdate` | `AdminUserRead` |
| `DELETE`| `/users/{user_id}` | 특정 사용자 삭제 | - | `{"message": "..."}` |

##### 3-2. 감사 로그 (`/api/v1/audit`)
| Method | Endpoint | 설명 | 응답(성공) |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | 시스템 전체 감사 로그 조회 | `List[AuditLogRead]` |

---

#### 4. CCTV 관리 API (`/api/v1/cctv`)

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | 운영 중인 전체 CCTV 목록 조회 | 필요 | - | `List[CCTVRead]` |
| `POST` | `/` | 새로운 CCTV 장치 등록 | 필요 | `CCTVCreate` | `CCTVRead` |
| `PUT` | `/{db_id}` | CCTV 정보 수정 | 필요 | `CCTVUpdate` | `CCTVRead` |
| `DELETE`| `/{db_id}` | 특정 CCTV 정보 삭제 | 필요 | - | `{"message": "..."}` |

---

#### 5. 탐색 및 분석 API (`/api/v1/search`)

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/history` | 과거 탐색 이력 조회 | 필요 | - | `List[SearchSessionRead]` |
| `POST` | `/start` | **자연어 기반 탐색 시작** | 필요 | `SearchStartRequest` | `{"search_id": "...", "auth_token": "..."}` |
| `POST` | `/callback` | *(AI용)* 분석 완료된 후보 데이터를 DB에 기록 | 필요 | `multipart/form-data` | `{"message": "Recorded"}` |
| `POST` | `/callback/complete` | *(AI용)* 탐색 세션 분석 종료 알림 | 필요 | `SearchCompleteRequest` | `{"message": "Complete"}` |
| `GET` | `/{search_id}/candidates` | 탐색 세션 결과 리스트 조회 | 필요 | - | `List[CandidateRead]` |
| `GET` | `/candidates/similarity/{candidate_id}` | **동일 객체 추적** (pgvector 검색) | 필요 | - | `List[CandidateRead]` |
| `POST` | `/stop` | 진행 중인 탐색 세션 중단 | 필요 | `{"search_id": "..."}` | `{"message": "Stopped"}` |

---

#### 6. 실시간 알림 (WebSocket)

*   **Endpoint**: `ws://{host}:{port}/api/v1/search/ws/{search_id}`
*   **새 후보 발견**: `{"type": "new_candidate", "priority": 1, "candidate": {...}}`
*   **탐색 완료**: `{"type": "search_complete", "search_id": "..."}`

---

#### 7. Edge 서버 수신 API (웹 백엔드 -> 엣지)

*   **Endpoint**: `POST /search` (Edge 서버에서 구현되는 엔드포인트)
*   **요청 데이터**:
```json
{
  "search_id": "string",
  "request_time": "string",
  "search_params": {
    "raw_text": "string",
    "time_range": {
        "search_start_time": "string",
        "search_end_time": "string"
    },
    "cctv_ids": ["string"]
  }
}
```

---

# Mamma-Mia Ingestion API Specification

## 기본 정보
*   **API 이름:** Mamma-Mia Ingestion API
*   **기본 URL:** `/api/v1`

---

## 엔드포인트: `POST /ingest`

### 설명
Edge CCTV로부터 이미지, 비디오, 메타데이터를 수신하여 처리하는 엔드포인트입니다.

### HTTP 상태 코드
`202 Accepted`

### 헤더 (Request Headers)
| 헤더 이름      | 유형   | 설명                                   | 필수 여부 |
| :------------- | :----- | :------------------------------------- | :-------- |
| `Authorization` | `string` | 인증을 위한 Bearer 토큰. `Bearer <token>` 형식 | 필수      |

### 요청 본문 (Request Body)
*   **Content-Type:** `multipart/form-data`

| 필드 이름         | 유형         | 설명                                              | 필수 여부 |
| :---------------- | :----------- | :------------------------------------------------ | :-------- |
| `thumbnail_image` | `File`       | 원본 썸네일 이미지 파일                             | 필수      |
| `clip_video`      | `File`       | 클립 비디오 파일                                    | 필수      |
| `meta_json`       | `string` (JSON) | JSON 형식의 메타데이터. 아래 `meta_json` 필드 구조 참조 | 필수      |

#### `meta_json` 필드 구조 (JSON)
```json
{
    "cctv_id": "string",        // CCTV 고유 ID (예: "CCTV_001")
    "event_id": "string",       // 이벤트 고유 ID (예: "EVENT_20231026_001")
    "search_id": "string",      // 검색 세션 ID (예: "SEARCH_SESSION_XYZ")
    "raw_text": "string",       // 이벤트와 관련된 원본 텍스트 설명 (예: "붉은 옷을 입은 사람이 쓰러짐")
    "priority": "integer",      // 이벤트 우선순위 (예: 1은 실시간, 그 외는 과거 데이터)
    "bbox": [                   // 감지된 객체의 바운딩 박스 목록
        [x1, y1, x2, y2],       // 각 바운딩 박스는 [x_min, y_min, x_max, y_max] 형식의 정수 또는 부동 소수점 배열
        // ... (여러 객체 감지 시)
    ],
    "edge_score": "float",      // 엣지 디바이스에서 계산된 이벤트 점수 (예: 0.95)
    "clip_start_time": "string",// 클립 시작 시간 (ISO 8601 형식 권장, 예: "2023-10-26T10:00:00Z")
    "clip_end_time": "string",  // 클립 종료 시간 (ISO 8601 형식 권장, 예: "2023-10-26T10:00:10Z")
    "duration_sec": "float",    // 클립 지속 시간 (초, 예: 10.5)
    "complete": "boolean"       // 이벤트 처리가 엣지에서 완료되었는지 여부 (true/false)
}
```
*   **`meta_json` 필수 키:** `cctv_id`, `event_id`, `search_id`, `raw_text`, `priority`, `bbox`

### 응답 (Responses)

#### `202 Accepted`
*   **설명:** 요청이 성공적으로 접수되어 백그라운드에서 처리 중입니다.
*   **응답 본문 예시 (JSON):**
    ```json
    {
        "status": "accepted",
        "pk": "search_id_cctv_id_event_id" // 생성된 이벤트의 고유 키 (예: "SEARCH_SESSION_XYZ_CCTV_001_EVENT_20231026_001")
    }
    ```

#### `400 Bad Request`
*   **설명:** `meta_json`의 JSON 형식이 잘못되었거나 필수 메타데이터 키가 누락되었습니다.
*   **응답 본문 예시:**
    ```json
    {
        "detail": "Invalid JSON format for metadata."
    }
    ```
    또는
    ```json
    {
        "detail": "Missing required metadata keys: ['cctv_id', 'event_id', 'search_id', 'raw_text', 'priority', 'bbox']"
    }
    ```

#### `401 Unauthorized`
*   **설명:** 유효한 `Authorization Bearer Token`이 제공되지 않았습니다.
*   **응답 본문 예시:**
    ```json
    {
        "detail": "Valid Authorization Bearer Token is required"
    }
    ```

#### `500 Internal Server Error`
*   **설명:** 서버 내부 오류 (예: 파일 저장 실패, Redis 데이터 저장 또는 스트림 큐에 추가 실패).
*   **응답 본문 예시:**
    ```json
    {
        "detail": "File saving failed: [에러 상세 내용]"
    }
    ```
    또는
    ```json
    {
        "detail": "Failed to save event data after saving files."
    }
    ```
