# S14P11B101 프로젝트 (Mamma-Mia)

본 프로젝트는 **텍스트 지시 기반 사람 탐색 Edge AI 시스템**입니다.  
처음 프로젝트를 클론하거나 파일을 전달받은 개발자를 위한 환경 설정 및 빌드 가이드를 제공합니다.

---

## 🛠 필수 환경 (Prerequisites)

- **Backend**: Python 3.10+
- **Frontend**: Node.js 18+ (npm 또는 pnpm)
- **Database**: PostgreSQL 15+ (반드시 `pgvector` 확장 모듈이 설치되어 있어야 함)

---

## 🗄 1. Database 설정 (PostgreSQL)

본 프로젝트는 고차원 벡터 검색을 위해 `pgvector`를 사용합니다.

1.  **데이터베이스 생성**:
    ```bash
    psql -U postgres
    CREATE DATABASE mamma_mia;
    ```
2.  **확장 모듈 및 테이블 생성**:
    - `app/mamma_mia_postgres_schema.sql` 파일을 실행하여 스키마를 초기화합니다.
    ```bash
    psql -U postgres -d mamma_mia -f app/mamma_mia_postgres_schema.sql
    ```

---

## 🐍 2. Backend 설정 (FastAPI)

1.  **위치 이동**: `cd app/backend/FastAPI`
2.  **가상환경 생성 및 활성화**:
    ```bash
    python -m venv .venv
    # Windows
    .\.venv\Scripts\activate
    # macOS/Linux
    source .venv/bin/activate
    ```
3.  **패키지 설치**:
    ```bash
    pip install -r requirements.txt
    ```
4.  **환경 변수 설정**:
    - `.env` 파일을 확인하거나 생성하여 DB 연결 정보를 입력합니다. (기본값은 `app/backend/FastAPI/.env` 참고)
5.  **서버 실행**:
    ```bash
    python main.py
    # 또는
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload
    ```

---

## ⚛️ 3. Frontend 설정 (Next.js)

1.  **위치 이동**: `cd app/frontend`
2.  **패키지 설치**:
    ```bash
    npm install
    ```
3.  **환경 변수 설정**:
    - `.env.local` 파일을 생성하거나 수정하여 백엔드 API 주소를 설정합니다.
    ```env
    NEXT_PUBLIC_API_BASE=http://localhost:8000
    ```
4.  **개발 서버 실행**:
    ```bash
    npm run dev
    ```

---

## 🚀 빠른 서버 실행 (Quick Start)

환경 설정(패키지 설치 및 DB 설정)이 모두 완료된 후에는 루트 폴더(`app/`)에 있는 스크립트를 사용하여 백엔드와 프론트엔드를 한 번에 실행할 수 있습니다.

- **Windows (CMD)**: `app/start_dev.bat` 실행
- **Windows (PowerShell)**: `app/start.ps1` 실행

---

## 📁 주요 폴더 구조

- `app/backend/FastAPI`: FastAPI 기반 REST API 서버
- `app/frontend`: Next.js 기반 웹 대시보드
- `app/mamma_mia_postgres_schema.sql`: DB 스키마 파일
- `docs/`: 프로젝트 관련 문서 (API 명세, 트러블슈팅 등)

## 📄 관련 문서
- [API 명세서](API_Specification.md)
- [성공 기준 정의서](docs/success_criteria.md)
- [DB 교체 트러블슈팅 (MySQL -> PostgreSQL)](docs/troubleshooting_db.md)
