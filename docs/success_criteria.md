# Success Criteria Specification (Story 1-2)

## 1. 목적
본 문서는 텍스트 지시 기반 사람 탐색 Edge AI 시스템에서  
**특정 person track이 사용자 요청(텍스트 조건)을 만족한다고 판단하는 기준**과  
그에 따른 **이벤트(Event) 발생 및 결과 반환 조건**을 정의한다.

본 기준은 다음 두 요청 유형에 공통으로 적용된다.
- 실시간 검색 (Real-time Preview)
- 과거 기록 검색 (Historical Search)

---

## 2. 기본 개념 정의

### 2.1 Person Track
- YOLO(person) + ByteTrack을 통해 생성된 동일 인물의 연속 프레임 묶음
- 하나의 track은 다음 lifecycle을 가진다.
  - `enter_ts_ms`: 사람이 처음 인식된 시점
  - `exit_ts_ms`: 사람이 더 이상 인식되지 않는 시점

### 2.2 Frame Score
- 각 프레임에서 사람 crop과 텍스트 쿼리 간의 CLIP similarity score
- 범위: `[0.0 ~ 1.0]`

### 2.3 Match Score
- 하나의 person track이 **요청 텍스트 조건을 얼마나 잘 만족하는지**를 나타내는 track-level 점수
- 이벤트 발생 판단 및 검색 후보 선별의 기준으로 사용된다.

---

## 3. Match Score 계산 방식

### 3.1 Track-level Aggregation
하나의 track에 포함된 frame score들 중 상위 k개를 사용하여 평균을 계산한다.

- 정의:
  - `match_score(track) = mean(top-k(frame_scores))`
- 기본값:
  - `k = 5`
- track 길이가 k보다 짧은 경우:
  - `k = min(k, num_frames)`

### 3.2 설계 의도
- 단일 프레임의 우연한 spike(max)에 의존하지 않음
- 반복적으로 조건을 만족한 프레임이 존재할 때만 높은 score 부여
- 실시간/과거 검색 모두에서 해석이 직관적임

---

## 4. 이벤트(Event) 정의

### 4.1 이벤트의 의미
이벤트는 다음을 의미한다.

> “해당 person track이  
> 사용자 요청 텍스트 조건을  
> **의미 있게 만족한 시간 구간이 존재함**을 시스템이 공식적으로 확정한 상태”

이벤트는 **결과 반환 및 클립 생성의 기준 단위**로 사용된다.

---

## 5. 이벤트 발생 조건

### 5.1 Score Threshold
- 기본 threshold: **0.30**
- 해당 값은 초기 기준이며, 추후 튜닝 가능하다.
- 조건: `match_score >= 0.30`

### 5.2 Temporal Condition (지속 조건)
이벤트는 아래 조건을 만족할 때 발생한다.

- `match_score >= threshold` 상태가
- **연속으로 1.0초 이상 유지될 것**

※ 본 조건은 “사람이 보이는 시간”이 아니라  
**“텍스트 조건을 만족하는 상태의 지속 시간”**을 의미한다.

### 5.3 이벤트 종료 조건
- 이벤트는 **person track 종료 시점(`exit_ts_ms`)에 강제 종료**된다.
- 중간에 match_score가 threshold 아래로 내려가더라도
  track이 유지되는 동안 이벤트는 유지된다.

### 5.4 Cooldown
- 이벤트 종료 후 **5.0초 동안**
- 동일 source에서 이벤트 재발생을 허용하지 않는다.

---

## 6. 요청 유형별 성공 판단

### 6.1 실시간 검색 (Real-time Preview)
- 요청 시점에 조건을 만족하는 track이 존재할 경우 성공으로 판단한다.
- 실시간 검색 반환에는 다음 프레임 정보가 포함된다.
  - `thumb_enter`: track enter 시점의 대표 프레임
  - `current_frame`: 요청 시점의 최신 프레임
- 추가 메타:
  - `track_id`
  - `enter_ts_ms`

※ 실시간 검색 응답은 clip 생성을 요구하지 않는다.

---

### 6.2 과거 기록 검색 (Historical Search)
- 저장된 track 메타 중 조건을 만족하는 track이 존재할 경우 성공으로 판단한다.
- 반환 과정에서:
  - 해당 track의 `enter_ts_ms ~ exit_ts_ms` 구간을 기준으로
  - clip을 생성 또는 복원하여 반환한다.
- 과거 검색 결과는 clip 기반 응답을 기본으로 한다.

---

## 7. 성공(Success)의 정의
본 시스템에서 “성공”은 다음을 의미한다.

- match_score 기준을 만족하는 track이 존재하고
- 요청 유형에 따라
  - 실시간 검색: 대표 프레임 및 현재 프레임을 정상 반환하거나
  - 과거 검색: clip을 정상 생성/복원하여 반환한 경우

※ 중앙 서버 업로드 성공 여부는 본 성공 정의에 포함하지 않는다.

---

## 8. 설정 및 확장 정책
- threshold, k, 지속 시간 등은 기본값을 가지되
- 실험/환경(PC, Jetson)별로 override 가능해야 한다.
- 기준 변경 시 본 문서와 코드 설정은 반드시 함께 수정되어야 한다.

---

## 9. 요약
- 사람 인식 여부는 YOLO 단계에서 이미 결정된다.
- 본 문서의 기준은 **“이 사람이 요청 텍스트에 적합한가”**를 판단하기 위한 것이다.
- 이벤트는 감시(push)와 요청(pull) 구조 모두에서
  - 의미 있는 시간 구간을 고정하는 핵심 단위로 사용된다.
