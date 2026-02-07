# MIA-SEARCH 프로젝트 API 명세서 (최신)

#### 1. 개요
이 프로젝트의 API는 **FastAPI**를 백엔드 프레임워크로 사용하며, 모든 통신은 JSON 형식을 따릅니다.
인증은 **JWT (JSON Web Token)** 방식을 사용하며, `Authorization: Bearer <token>` 헤더를 통해 인증 정보를 전달합니다.

*   **Base URL**: `/api/v1`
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
    "roles": ["admin", "user"],
    "is_active": true
  }
}
```

---

#### 3. 관리자 전용 API

모든 엔드포인트는 **Admin** 권한(`roles`에 'admin' 포함)이 필요합니다.

##### 3-1. 사용자 관리 (`/api/v1/admin/users`)

| Method | Endpoint | 설명 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | 전체 사용자 목록 조회 | - | `List[AdminUserRead]` |
| `POST` | `/` | 새로운 사용자 생성 (비밀번호 미입력 시 자동 생성) | `AdminUserCreate` | `AdminUserRead` |
| `PATCH` | `/{user_id}` | 사용자 정보 수정 (권한, 활성 상태) | `AdminUserUpdate` | `AdminUserRead` |
| `DELETE`| `/{user_id}` | 특정 사용자 삭제 (자기 삭제 불가) | - | `{"message": "..."}` |
| `POST` | `/{user_id}/reset-password` | 사용자의 비밀번호 초기화 및 임시 비밀번호 반환 | - | `{"new_password": "..."}` |

##### 3-2. 감사 로그 (`/api/v1/audit`)

| Method | Endpoint | 설명 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | 시스템 전체 감사 로그 조회 (최신순) | - | `List[AuditLogRead]` |

---

#### 4. CCTV 관리 API (`/api/v1/cctv`)

CCTV 장치 및 위치 정보를 관리합니다.

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | 운영 중인 전체 CCTV 목록 조회 | 필요 | - | `List[CCTVRead]` |
| `GET` | `/{db_id}` | 특정 CCTV의 상세 정보 조회 | 필요 | - | `CCTVRead` |
| `POST` | `/` | 새로운 CCTV 장치 등록 (필수: cctv_id, label, cctv_url) | 필요 | `CCTVCreate` | `CCTVRead` |
| `PUT` | `/{db_id}` | CCTV 정보(위치, URL 등) 수정 | 필요 | `CCTVUpdate` | `CCTVRead` |
| `DELETE`| `/{db_id}` | 특정 CCTV 정보 삭제 | 필요 | - | `{"message": "..."}` |

---

#### 5. 탐색 및 추적 API (`/api/v1/search`)

자연어 검색, 결과 조회 및 동일 인물 추적 기능을 제공합니다.

| Method | Endpoint | 설명 | 인증 | 요청(Body) / 비고 | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/history` | 로그인한 사용자의 과거 탐색 이력 조회 | 필요 | - | `List[SearchSessionRead]` |
| `POST` | `/start` | **자연어 기반 탐색 시작** (Edge 알림 포함) | 필요 | `SearchStartRequest` | `{"search_id": "...", "auth_token": "..."}` |
| `POST` | `/callback` | *(내부 AI용)* 분석 완료된 후보 데이터를 DB에 기록 | 필요 | **Header**: `Bearer <auth_token>`, `AICallbackRequest` | `{"message": "Recorded", ...}` |
| `POST` | `/callback/complete` | *(내부 AI용)* 특정 탐색 세션의 분석 종료를 알림 | 필요 | **Header**: `Bearer <auth_token>`, `SearchCompleteRequest` | `{"message": "Complete"}` |
| `GET` | `/{search_id}/candidates` | 특정 탐색 세션의 결과(후보군) 리스트 조회 | 필요 | Path: `search_id` (UUID) | `List[CandidateRead]` |
| `GET` | `/candidates/similarity/{candidate_id}` | **동일 객체 추적**: 특정 후보와 유사한 객체들을 조회 (백엔드 pgvector 검색) | 필요 | Path: `candidate_id` (integer) | `List[CandidateRead]` |
| `POST` | `/stop` | 진행 중인 탐색 세션 중단 | 필요 | `{"search_id": "..."}` | `{"message": "Stopped"}` |

---

#### 6. 주요 데이터 모델 (JSON Example)

**Candidate (후보 객체):**
```json
{
  "id": 12,
  "event_uid": "cand-uuid-123",
  "cctv_id": "CAM-001",
  "seen_at": "2026-01-30T14:20:00",
  "similarity": 0.95,
  "edge_score": 0.88,
  "cameraName": "북측 광장 (CAM-001)",
  "thumbnailUrl": "/storage/candidates/.../img.jpg",
  "videoUrl": "/storage/candidates/.../vid.mp4",
  "duration": 10.0
}
```

**CCTV:**
```json
{
  "id": 1,
  "cctv_id": "CAM-001",
  "label": "본관 정문 CCTV",
  "location": "본관 1층 로비",
  "cctv_url": "http://192.168.0.10:8001",
  "x_pos": 12.5,
  "y_pos": 88.0,
  "is_active": true,
  "status": "online"
}
```

---

#### 7. 정적 파일 접근 (`/storage`)

분석된 이미지와 영상 클립은 다음 경로를 통해 직접 접근 가능합니다.

*   이미지: `http://{host}:{port}/storage/candidates/{search_id}/images/{filename}.jpg`
*   영상: `http://{host}:{port}/storage/candidates/{search_id}/clips/{filename}.mp4`

---

#### 8. 실시간 알림
*   **WebSocket (`/ws/{search_id}`)**: 특정 탐색 세션의 실시간 발견 정보를 클라이언트에 브로드캐스트합니다.
    *   `{"type": "new_candidate", "priority": 1, "candidate": {...}}`
    *   `{"type": "search_complete", "search_id": "..."}`

---

#### 9. Edge 서버 수신 API (Edge Server API)
이 API는 **웹 백엔드가 각 엣지 서버(CCTV)에 호출**하는 규격입니다.

*   **Endpoint**: `POST /search`
*   **인증 (Auth)**: `Authorization: Bearer <auth_token>` (Header 필수)
*   **요청 데이터 (Body)**:
```json
{
  "search_id": "string",       // 탐색 세션 고유 ID
  "request_time": "string",    // 백엔드 요청 시각 (ISO 8601)
  "raw_text": "string",        // 자연어 검색 프롬프트
  "search_start_time": "string", // 탐색 범위 시작 시각
  "search_end_time": "string",   // 탐색 범위 종료 시각
  "cctv_id": "string",         // 해당 엣지의 식별자 (CAM01 등)
  "extra_metadata": {}         // 추가 탐색 옵션
}
```
*   **엣지 의무 사항**:
    - 수신한 `auth_token`을 저장해두었다가, 분석 결과를 **Main AI로 전달할 때 Header에 담아 전송**해야 함.
    - 데이터 전송 시 `multipart/form-data` 포맷 권장.
