
# 🚀 Mamma Mia 프로젝트 웹 배포 환경 구축 가이드 

이 문서는 프로젝트 초기 다운로드 후 EC2 서버 인프라를 설정하고 서비스를 가동하기 위한 전체 과정을 담고 있습니다.

## 1. 서버 접속 및 초기 보안 설정

`.pem` 키 파일은 `C:/User/SSAFY/.ssh` 경로에 보관하는 것을 권장합니다.

```bash
# 1. EC2 접속
ssh -i I14B101T.pem ubuntu@3.36.97.125

# 2. 방화벽 설정 (UFW)
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 3000/tcp
sudo ufw allow 8000/tcp
sudo ufw enable

```

---

## 2. 프로젝트 다운로드 (Git Clone)

서버의 사용자 홈 디렉토리로 이동하여 프로젝트 저장소를 복제합니다.

```bash
cd ~
git clone https://lab.ssafy.com/s14-webmobile3-sub1/S14P11B101.git mamma-mia

```

---

## 3. 필수 시스템 패키지 설치 (FFmpeg 포함)

시스템 패키지를 최신화하고, 미디어 처리를 위한 **FFmpeg** 및 가상환경 도구들을 설치합니다.

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git ffmpeg python3-venv python3-pip nginx

```

---

## 4. PostgreSQL 및 pgvector 설치/설정

### 4.1 PostgreSQL 및 빌드 도구 설치

```bash
sudo apt install -y postgresql postgresql-contrib postgresql-server-dev-all build-essential

```

### 4.2 pgvector 설치 (소스 빌드)

```bash
cd /tmp
git clone --branch v0.5.1 https://github.com/pgvector/pgvector.git
cd pgvector
make && sudo make install

```

### 4.3 데이터베이스 생성 및 스키마 적용

**[중요]** 여기서 설정한 비밀번호는 나중에 백엔드 `.env` 파일의 `POSTGRES_PASSWORD`와 반드시 일치해야 합니다.

```bash
sudo -i -u postgres
psql

# SQL 내부 실행
CREATE DATABASE mamma_mia_db;
# 'YOUR_DB_PASSWORD' 자리에 실제 사용할 강력한 비밀번호를 입력하세요.
CREATE USER mamma_user WITH PASSWORD 'YOUR_DB_PASSWORD'; 
GRANT ALL PRIVILEGES ON DATABASE mamma_mia_db TO mamma_user;
\c mamma_mia_db
CREATE EXTENSION IF NOT EXISTS vector; # pgvector 활성화
\q

# 스키마 파일 적용 (경로: ~/mamma-mia/app/mamma_mia_postgres_schema.sql)
psql -d mamma_mia_db -f ~/mamma-mia/app/mamma_mia_postgres_schema.sql
exit

```

---

## 5. 백엔드(FastAPI) 설정

### 5.1 Python 3.10 환경 구축

```bash
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update
sudo apt install -y python3.10 python3.10-venv python3.10-distutils

cd ~/mamma-mia/app/backend/FastAPI
python3.10 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

```

### 5.2 백엔드 환경 변수(.env) 설정

`nano ~/mamma-mia/app/backend/FastAPI/.env` 파일을 생성하여 아래 내용을 입력하세요.

```ini
# PostgreSQL 연결 정보
POSTGRES_USER=mamma_user
POSTGRES_PASSWORD=YOUR_DB_PASSWORD # 4.3에서 설정한 비밀번호와 반드시 일치시킬 것
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=mamma_mia_db

# Security 설정 (JWT Token)
SECRET_KEY=YOUR_SECURE_SECRET_KEY # 프로젝트용 고유 보안 키를 입력하세요.
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# Environment 및 CORS 설정
# - ENV=development: 개발 모드. AI 엔진 없이도 더미 데이터로 탐색 시뮬레이션이 작동합니다.
# - ENV=production: 운영 모드. 실제 엣지 기기 및 AI 서버 연동을 통해서만 데이터가 수신됩니다.
ENV=production 

# [중요] ALLOWED_ORIGINS: 서비스 도메인 또는 IP가 변경될 경우 반드시 해당 주소를 추가해야 합니다.
# (콤마로 구분하여 입력, 프론트엔드가 접속하는 모든 주소를 포함해야 CORS 에러가 발생하지 않습니다.)
ALLOWED_ORIGINS=http://YOUR_DOMAIN_OR_IP,http://YOUR_DOMAIN_OR_IP:3000,http://localhost:3000

```

### 5.3 [선택 사항] 개발/데모 모드 및 더미 데이터 설정

프로젝트를 새로 다운로드받은 사용자가 실제 AI 엔진 없이도 UI/UX를 테스트해볼 수 있도록 **더미 데이터 시뮬레이션** 기능을 제공합니다.

1.  **더미 데이터 경로**: `app/backend/FastAPI/storage/candidates/sample_template`
2.  **설정 방법**:
    *   초기 상태에서 해당 경로에 데이터가 없다면, `storage/candidates/sample_template.zip` 압축 파일을 해당 폴더명으로 압축 해제하세요. (코드상에서 자동으로 압축 해제를 시도하기도 합니다.)
    *   `.env` 파일의 `ENV` 값을 `development`로 설정합니다.
3.  **작동 방식**: 탐색(Search)을 시작하면 AI 엔진이 결과를 보내주는 것처럼 일정 간격으로 `sample_template` 내의 이미지와 영상이 실시간 알림 및 과거 후보군으로 등록됩니다.

---

### 5.4 서비스 가동 (Systemd 등록)

`sudo nano /etc/systemd/system/mamma-mia-backend.service`

```ini
[Unit]
Description=Mamma Mia FastAPI Backend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/mamma-mia/app/backend/FastAPI
ExecStart=/home/ubuntu/mamma-mia/app/backend/FastAPI/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target

```

```bash
sudo systemctl daemon-reload
sudo systemctl enable mamma-mia-backend
sudo systemctl start mamma-mia-backend

```

---

## 6. 프론트엔드(Next.js) 설정

### 6.1 Node.js 설치

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
source ~/.bashrc
nvm install 24

```

### 6.2 프론트엔드 환경 변수(.env.production) 설정

**[주의]** 빌드(`npm run build`) 전에 반드시 백엔드 API 주소를 명시해야 합니다.

`nano ~/mamma-mia/app/frontend/.env.production`

```ini
# 백엔드 API 주소 (배포용 도메인 또는 IP와 8000포트 지정)
NEXT_PUBLIC_API_BASE=http://YOUR_DOMAIN_OR_IP:8000

```

### 6.3 빌드 및 PM2 실행

```bash
cd ~/mamma-mia/app/frontend
npm install
npm run build

# PM2 설치 및 실행
sudo npm install -g pm2
pm2 start npm --name "mia-frontend" -- start -- -p 3000
pm2 save

```

---

## 7. Nginx 리버스 프록시 설정 (최종 관문)

`sudo nano /etc/nginx/sites-available/mamma-mia`

```nginx
server {
    listen 80;
    server_name i14b101.p.ssafy.io 3.36.97.125;

    # Frontend (Next.js) 연결
    location / {
        proxy_pass http://localhost:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # Backend API 연결
    location /api {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

```

```bash
# 설정 활성화 및 재시작
sudo ln -s /etc/nginx/sites-available/mamma-mia /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl restart nginx

```

---