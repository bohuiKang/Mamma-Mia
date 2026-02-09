
---

# Cloudflare Tunnel 포팅 매뉴얼

*(Edge CCTV 장비 외부 연결 구성)*

## 1. 목적

본 문서는 Edge CCTV 장비(Jetson 기반)에 **Cloudflare Tunnel**을 포팅하여
공인 IP나 포트 포워딩 없이 외부(중앙 서버 또는 운영자)에서
안전하게 접근할 수 있도록 구성하는 방법을 설명한다.

---

## 2. 적용 환경

### 2.1 하드웨어

* Jetson Orin Nano (Linux, Ubuntu 기반)

### 2.2 소프트웨어

* Ubuntu 20.04+ / JetPack 환경
* Python 기반 FastAPI 또는 Flask 서버
* `systemd` 사용 가능 환경

### 2.3 네트워크

* 사설망(NAT) 환경
* 외부 inbound 포트 개방 불필요

---

## 3. Cloudflare Tunnel 개요

Cloudflare Tunnel은 Edge 장비가 **Cloudflare**로
암호화된 outbound 연결을 생성하고, 외부 요청은 Cloudflare를 통해
해당 연결로 전달되는 구조이다.

### 핵심 특징

* Edge 장비 IP 비공개
* 포트 포워딩 불필요
* TLS 자동 적용
* Zero Trust 확장 가능

---

## 4. 포팅 절차 요약

```
1. cloudflared 설치
2. Cloudflare 계정 인증
3. Tunnel 생성
4. 로컬 서비스 매핑
5. DNS 연결
6. systemd 서비스 등록
7. 동작 확인
```

---

## 5. 세부 포팅 절차

### 5.1 cloudflared 설치

```bash
sudo apt update
sudo apt install -y cloudflared
```

설치 확인:

```bash
cloudflared --version
```

---

### 5.2 Cloudflare 계정 인증

```bash
cloudflared tunnel login
```

* 브라우저가 열리며 Cloudflare 로그인 요청
* 인증 완료 시 인증서가 로컬에 저장됨

---

### 5.3 Tunnel 생성

```bash
cloudflared tunnel create cctv-edge
```

결과:

* Tunnel ID 생성
* `/etc/cloudflared/<TUNNEL_ID>.json` 자격증명 파일 생성

---

### 5.4 Tunnel 설정 파일 작성

```bash
sudo mkdir -p /etc/cloudflared
sudo nano /etc/cloudflared/config.yml
```

#### 예시 설정

```yaml
tunnel: <TUNNEL_ID>
credentials-file: /etc/cloudflared/<TUNNEL_ID>.json

ingress:
  - hostname: cctv.example.com
    service: http://localhost:8000
  - service: http_status:404
```

설명:

* `localhost:8000` → Edge 장비에서 실행 중인 FastAPI/Flask
* hostname은 Cloudflare DNS에 연결됨

---

### 5.5 DNS 레코드 연결

```bash
cloudflared tunnel route dns cctv-edge cctv.example.com
```

* Cloudflare DNS에 자동으로 CNAME 등록
* 별도 DNS 수동 설정 불필요

---

### 5.6 Tunnel 실행 테스트

```bash
cloudflared tunnel run cctv-edge
```

브라우저에서:

```
https://cctv.example.com
```

정상 응답 확인

---

## 6. systemd 서비스 등록 (자동 실행)

### 6.1 서비스 파일 생성

```bash
sudo nano /etc/systemd/system/cloudflared.service
```

```ini
[Unit]
Description=Cloudflare Tunnel
After=network.target

[Service]
ExecStart=/usr/bin/cloudflared tunnel run cctv-edge
Restart=always
User=root

[Install]
WantedBy=multi-user.target
```

---

### 6.2 서비스 활성화

```bash
sudo systemctl daemon-reexec
sudo systemctl daemon-reload
sudo systemctl enable cloudflared
sudo systemctl start cloudflared
```

상태 확인:

```bash
systemctl status cloudflared
```

---

## 7. 운영 시 주의사항

### 7.1 Edge 서비스 의존성

* FastAPI / Flask가 먼저 실행되어 있어야 정상 동작
* 권장 순서:

  1. CCTV Recorder 서비스
  2. API 서버
  3. cloudflared

### 7.2 보안 확장

* Cloudflare Access 적용 시:

  * 특정 계정만 접근 허용
  * 관리자 인증 가능
* Edge 장비 직접 노출 없음

---

## 8. 포팅 완료 후 구조

```
[ External User / Central Server ]
        |
        | HTTPS
        v
[ Cloudflare Network ]
        |
        | Encrypted Tunnel
        v
[ Jetson CCTV ]
   - Recorder
   - API Server
```

---

## 9. 포팅 효과 요약

* 공인 IP 불필요
* 포트 포워딩 제거
* Edge 보안 강화
* 네트워크 변경에도 URL 유지
* 실서비스 환경에 적합한 구조

---

## 10. 한 줄 요약 (문서용)

> Cloudflare Tunnel을 포팅하여 Edge CCTV 장비를 외부에 직접 노출하지 않고, 암호화된 터널을 통해 중앙 서버와 안정적으로 통신하도록 구성하였다.

