### MIA-SEARCH 프로젝트 API 명세서 (최신판)

#### 1. 개요

이 프로젝트의 API는 **Flask**를 중심으로 구성되어 있으며, 프론트엔드(Vue.js)는 대부분 Flask API를 호출합니다. Flask는 일부 요청(검색 등)을 내부적으로 **FastAPI**에 전달(프록시)하는 구조를 가집니다.

*   **프론트엔드 (Vue.js)** <-> **주요 백엔드 (Flask)** <-> **내부 서비스 (FastAPI)**

<br>

#### 2. 인증 API (Flask)

사용자 로그인 및 인증 토큰 발급을 담당합니다.

| Method | Endpoint | 설명 | 인증 | 요청(Body) | 응답(성공) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | 사용자 이름과 비밀번호로 로그인 | 없음 | `{"username": "...", "password": "..."}` | `{"access_token": "...", "user": {...}}` |

<br>

#### 3. 데이터 조회/처리 API (Flask)

프론트엔드의 주요 화면 구성을 위한 데이터를 제공하거나, 검색을 요청합니다.

| Method | Endpoint | 설명 | 인증 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/admin/audit-logs` | 감사 로그 목록 조회 | **Admin** | 관리자 페이지에서 사용 |
| `GET` | `/api/v1/cameras` | 전체 CCTV 카메라 목록 조회 | Admin/Operator | 현재 Mock 데이터 반환 |
| `GET` | `/api/v1/sessions` | 탐색 세션 목록 조회 | Admin/Operator | 현재 Mock 데이터 반환 |
| `POST`| `/search` | **자연어 검색 요청** | Admin/Operator | <span style="color:gray">*내부적으로 FastAPI의 `/api/v1/search/compile` 호출*</span> |
| `GET` | `/api/v1/candidates/live` | **(신규)** 실시간으로 탐지된 후보 조회 | Admin/Operator | 최근 N초/분 이내의 후보 목록 |
| `GET` | `/api/v1/candidates/history` | **(신규)** 과거 이력에 대한 후보 조회 | Admin/Operator | DB에서 시간/세션 기준으로 검색 |
| `GET` | `/api/v1/candidates/<id>` | **(신규)** 특정 후보의 상세 정보 조회 | Admin/Operator | 단일 후보의 상세 정보 |

<br>

#### 4. 실시간 및 내부 API (FastAPI)

실시간 데이터 전송 및 AI 모델 연동을 담당합니다. 프론트엔드가 직접 호출하는 경우는 드물고, 주로 다른 백엔드나 특정 클라이언트가 사용합니다.

| Type | Endpoint | 설명 | 인증 | 메시지 포맷 (예시) |
| :--- | :--- | :--- | :--- | :--- |
| **WebSocket** | `/ws/alerts` | 실시간 탐지 알림 수신 | JWT | **서버 -> 클라이언트**:<br>`{"type": "DETECTION", "payload": {...}}` |
| `POST` | `/api/v1/search/compile`| <span style="color:gray">*(내부용)*</span> 검색어 처리 | 서비스 토큰 | `{"prompt": "..."}` |
| `GET`| `/api/v1/clips/<id>/timestamp`| <span style="color:gray">*(미사용)*</span> 영상 클립 정보 조회 | JWT | 없음 |
| `POST`| `/api/v1/candidates`| <span style="color:gray">*(내부용)*</span> 후보자 데이터 수신 | 서비스 토큰 | `{...}` |