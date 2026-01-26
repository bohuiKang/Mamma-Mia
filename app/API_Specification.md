# MIA-SEARCH 프로젝트 API 명세서

#### 1. 개요

이 프로젝트의 API는 **FastAPI**를 백엔드 프레임워크로 사용하며, 프론트엔드는 **Next.js (React)**로 구성되어 있습니다.

*   **프론트엔드 (Next.js)** <-> **백엔드 (FastAPI)**

<br>

---

#### 2. 인증 API (`/api/v1/auth`)

사용자 로그인 및 인증 토큰 발급을 담당합니다.

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/login` | 사용자 이름과 비밀번호로 로그인 | 없음 | `{"username": "...", "password": "..."}` | `{"access_token": "...", "user": {...}}` |

<br>

---

#### 3. 사용자 관리 API (`/api/v1/admin/users`)

관리자가 사용자를 관리하는 기능에 대한 API입니다. 모든 엔드포인트는 **Admin** 권한이 필요합니다.

| Method | Endpoint | 설명 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | 전체 사용자 목록 조회. 페이지네이션, 검색, 필터링 지원. | `(Query Params)` | `{"items": [...], "total": ...}` |
| `POST` | `/` | 새로운 사용자 생성. | `{"username": "..", "password": "..", "roles": ["..."]}` | `{"id": ..., "username": ..., ...}` |
| `GET` | `/{user_id}` | 특정 사용자의 상세 정보 조회. | - | `{"id": ..., "username": ..., ...}` |
| `PATCH` | `/{user_id}` | 사용자 정보 수정 (상태, 권한 등). | `{"status": "inactive"}` 또는 `{"roles": ["..."]}` | `{"id": ..., "status": "inactive", ...}` |
| `DELETE`| `/{user_id}` | 특정 사용자 삭제. | - | `{"detail": "User deleted"}` |
| `POST` | `/{user_id}/reset-password` | 사용자의 비밀번호를 초기화하고 임시 비밀번호를 반환. | - | `{"new_password": "..."}` |

<br>

---

#### 4. 데이터 조회 API

시스템의 주요 데이터를 조회합니다.

| Method | Endpoint | 설명 | 인증 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/audit` | 감사 로그 목록 조회 | **Admin** | |
| `GET` | `/api/v1/cameras` | 전체 CCTV 카메라 목록 조회 | Admin/Operator | |
| `GET` | `/api/v1/sessions` | 탐색 세션 목록 조회 | Admin/Operator | |
| `GET` | `/api/v1/candidates/live` | 실시간으로 탐지된 후보 조회 | Admin/Operator | |
| `GET` | `/api/v1/candidates/history`| 과거 이력에 대한 후보 조회 | Admin/Operator | |
| `GET` | `/api/v1/candidates/<id>`| 특정 후보의 상세 정보 조회 | Admin/Operator | |

<br>

---

#### 5. 실시간 및 내부 API

| Type | Endpoint | 설명 | 인증 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| **WebSocket** | `/ws/alerts` | 실시간 탐지 알림 수신 | JWT | |
| `POST`| `/search` | **자연어 검색 요청** | Admin/Operator | 내부적으로 AI 모델 연동 |
| `POST` | `/api/v1/search/compile`| *(내부용)* 검색어 처리 | 서비스 토큰 | |
| `POST`| `/api/v1/candidates`| *(내부용)* 후보자 데이터 수신 | 서비스 토큰 | |
