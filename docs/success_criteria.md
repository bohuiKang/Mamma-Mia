# Success Criteria Specification (Story 1-2)
> Implementation-aligned Specification (Story 3-3 / Story 5-1 기준)

## 1. 목적
본 문서는 텍스트 지시 기반 사람 탐색 Edge AI 시스템에서  
**특정 person track이 사용자 요청(텍스트 조건)을 만족했다고 판단하는 공식 기준**과  
그에 따른 **이벤트(Event) 발생 및 성공(Success) 판단 조건**을 명확히 정의한다.

본 문서는 단순 가이드가 아닌,  
**시스템 동작을 고정하는 Specification 문서**를 목적으로 한다.

본 기준은 다음 두 요청 유형에 공통으로 적용된다.
- 실시간 검색 (Real-time Preview)
- 과거 기록 검색 (Historical Search)

---

## 2. 기본 개념 정의 (본 문서 기준)

### 2.1 Person Track
- YOLO(person) + ByteTrack을 통해 생성된 동일 인물의 연속 프레임 묶음
- 하나의 track은 다음 lifecycle을 가진다.
  - `enter_ts_ms`: 최초 인식 시점
  - `exit_ts_ms`: 인식 종료 시점
- track은 성공 판단, 이벤트, clip 생성의 **최소 단위**이다.

---

### 2.2 Frame Score
- 각 프레임에서 사람 crop과 텍스트 쿼리 간의 CLIP similarity score
- 범위: `[0.0 ~ 1.0]`
- frame score는 **순간적 유사도 값**이며,
  성공 여부를 직접 판단하지 않는다.

---

### 2.3 Match Score
- 하나의 person track이 요청 텍스트 조건을
  **얼마나 안정적으로 만족했는지**를 나타내는 track-level 점수
- 본 문서에서 정의하는 모든 성공/이벤트 판단의 **유일한 score 기준**이다.

---

## 3. Match Score 계산 방식

### 3.1 Track-level Aggregation
하나의 track에 포함된 frame score들 중 **상위 k개**를 사용하여 평균을 계산한다.

```text
match_score(track) = mean(top-k(frame_scores))
```

- 기본값:
  - `k = 5`
- track 길이가 k보다 짧은 경우:
  - `k = min(k, num_frames)`

---

### 3.2 설계 의도
- 단일 프레임 spike(max)에 의존하지 않기 위함
- 텍스트 조건을 **반복적으로 만족한 경우만** 높은 score 형성
- 실시간 / 과거 검색 모두에서 재현 가능한 기준 제공

---

## 4. 이벤트(Event) 정의

이벤트(Event)는 다음 상태를 의미한다.

> “해당 person track이  
> 사용자 요청 텍스트 조건을  
> **의미 있는 시간 동안 만족했다고 시스템이 확정한 상태**”

- 이벤트는 **논리적 판단 단위**이며
- clip 생성 및 결과 반환의 **trigger**로 사용된다.

---

## 5. 이벤트 발생 및 유지 조건

### 5.1 발생 조건 (Trigger)
이벤트는 다음 조건을 **모두 만족할 때 단 한 번 발생**한다.

- `match_score(track) >= threshold`
- 위 상태가 **연속으로 1.0초 이상 유지**

기본값:
- `threshold = 0.30`
- 1.0초는 입력 FPS 기준의 연속 프레임 수로 환산된다.

---

### 5.2 이벤트 유지 모델 (Latch Model)
- 이벤트는 **한 번 발생하면 latch 상태로 유지된다.**
- 이벤트 발생 이후:
  - frame score 또는
  - match_score가 일시적으로 threshold 아래로 내려가더라도
- **track이 종료되기 전까지 이벤트 상태는 유지된다.**

※ 이벤트 발생 조건과 유지 조건은 **의도적으로 분리**된다.

---

### 5.3 이벤트 종료 조건
- 이벤트는 **person track 종료 시점(`exit_ts_ms`)에 강제 종료**된다.
- 이벤트는 track lifecycle을 초과하여 유지되지 않는다.

---

### 5.4 Cooldown
- 이벤트 종료 후 **5.0초 동안**
- 동일 source(카메라/스트림)에서 동일 조건의 이벤트 재발생을 허용하지 않는다.

---

## 6. 요청 유형별 성공 판단

### 6.1 실시간 검색 (Real-time Preview)
- 요청 시점에 **이벤트 상태의 track이 존재**하면 성공으로 판단한다.
- 반환 정보:
  - `thumb_enter`
  - `current_frame`
  - `track_id`
  - `enter_ts_ms`

※ 실시간 검색은 clip 생성을 요구하지 않는다.

---

### 6.2 과거 기록 검색 (Historical Search)
- 이벤트가 발생한 track이 존재하면 성공으로 판단한다.
- 해당 track의 `enter_ts_ms ~ exit_ts_ms` 구간을 기준으로
  clip을 생성 또는 복원하여 반환한다.
- clip 정책은 Story 5-1을 따른다.

---

## 7. 성공(Success)의 정의
본 시스템에서 성공이란:

- 이벤트 발생 조건을 만족한 track이 존재하고
- 요청 유형에 따라
  - 실시간 검색: 프레임 정보를 정상 반환하거나
  - 과거 검색: clip을 정상 생성/복원한 경우를 의미한다.

※ 중앙 서버 업로드 성공 여부는 본 성공 정의에 포함하지 않는다.

---

## 8. 설정 및 변경 정책
- threshold, k, 지속 시간은 기본값을 가지되 override 가능하다.
- 기준 변경 시:
  - 본 문서와
  - 코드 설정은 반드시 함께 수정되어야 한다.

---

## 9. 요약
- 사람 인식 여부는 YOLO 단계에서 이미 결정된다.
- 본 문서는 **“이 사람이 요청 텍스트에 부합하는가”**를 판단하는
  공식 성공 기준을 정의한다.
- 이벤트는 시스템 전반에서
  **의미 있는 시간 구간을 고정하는 핵심 단위**이다.