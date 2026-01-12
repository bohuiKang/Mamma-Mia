## 📂 브랜치 명명 규칙 (Branch Naming Convention)


### 1. 기본 브랜치 (Main Branches)
- **main** : 실제 배포용. 가장 안정적인 상태입니다.
- **develop** : 개발 통합 브랜치. 모든 파트의 기능이 합쳐지는 기준점입니다.
### 2. 기능 브랜치 (Supporting Branches)  
[분류] / [파트] - [핵심내용]

| 분류 (Type) | 용도 | 예시 |  
| --- | --- | --- |
| feature/ | 신규 기능 개발 | feature/ai-model-yolo |
| fix/ | 버그 수정 | feature/fw-sensor-error |
| refactor/ | style(포맷팅) + refactor(구조 개선) | refactor/be-db-query |
| chore/ | docs(문서) + chore(설정)	| chore/be-node-install	|


### 🛠️ 파트별 키워드 (Part Keywords)

**fw**: Firmware / Hardware (센서 제어, 아두이노, 임베디드 등)

**ai**: Artificial Intelligence (데이터 전처리, 모델 학습, 추론 등)

**be**: Backend (서버 로직, 데이터베이스, API 등)

**fe**: Frontend (웹 대시보드, 모바일 UI 등)

**common**: 공통 문서, 설정, 초기 세팅 등


### 🌲 브랜치 시각화 예시
```
develop (전체 통합)
 ├─ feature/fw-dht11-driver    (펌웨어 담당: 온습도 센서 기능)
 ├─ feature/ai-object-detect   (AI 담당: 객체 인식 모델 작업)
 ├─ feature/be-rest-api        (백엔드 담당: API 서버 구축)
 ├─ fix/fe-chart-error         (프론트 담당: 차트 렌더링 수정)
 └─ chore/common-readme         (공통: README 프로젝트 명세 추가)
 ```

### ✅ 브랜치 생성 시 지켜야 할 약속 (Rules)
1. **소문자만** 사용: Feature/AI-Model (X) → feature/ai-model (O)

2. **단어 구분**: 공백 대신 **하이픈(-)** 을 사용합니다.

3. **명확한 설명**: feature/fw-work처럼 모호한 이름보다는 feature/fw-motor-control처럼 구체적인 명사를 사용하세요.

4. **브랜치 수명**: 작업이 완료되어 develop에 머지(Merge)된 브랜치는 즉시 삭제하여 목록을 깔끔하게 유지합니다.

5. **동기화**: 작업을 시작하기 전 항상 develop 브랜치에서 최신 코드를 pull 받은 뒤 브랜치를 생성하세요.

6. 작업을 push하기 전 pull 받아 신규 업데이트를 확인하세요.

## 📂 커밋 메시지 컨벤션 (Angular Style)
[타입] _ [위치] _ [상세내용]  
ex) feat_pwd_coding

| 타입 | 설명 |
| --- | --- |
| feature | 새로운 기능 추가 |
| fix | 버그 수정 |
| refactor | 코드 리팩토링, 포맷팅 |
| chore | 빌드 설정, 패키지 매니저 설정 등 기타 작업, 문서 수정 (README, Wiki 등) |
