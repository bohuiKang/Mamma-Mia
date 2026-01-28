# Text Query DSL v1 (Story 3-1)

자연어 사람 탐색 명령을 기계가 처리 가능한 구조(JSON)로 변환하기 위한 DSL 규격이다.
Qwen 기반 파서의 입력/출력 계약(SSOT)으로 사용한다.

---

## 0. 목적

- 자연어 → 구조화 쿼리 변환
- 이벤트/트랙 매칭 로직과 명확히 분리된 계약
- 중앙 API 및 로그/재현을 고려한 안정적인 포맷

---

## 1. 기본 원칙

- schema_version으로 파싱 분기
- 필드 추가는 허용, breaking change는 version 업
- 파싱 실패 시에도 schema를 만족하는 fallback 결과를 생성한다

---

## 2. 최상위 구조 (예시)

예시 JSON 구조:

{
  "schema_version": "text_query_v1",
  "raw_text": "a person in red",
  "target": "person",
  "clauses": [],
  "confidence": 0.87,
  "notes": ""
}

---

## 3. 필드 정의

### 3.1 schema_version (필수)
- 고정값: "text_query_v1"

### 3.2 raw_text (필수)
- 사용자 입력 원문
- 로그/재현/디버깅 목적

### 3.3 target (필수)
- 탐색 대상의 상위 클래스
- 현재 허용 값:
  - person

### 3.4 clauses (필수)
- 탐색 조건 리스트
- 각 clause는 독립적 필터 조건을 의미한다

clause 구조 예시:

{
  "type": "upper_color",
  "value": "red"
}

허용 type 예시:
- upper_color
- lower_color
- age_hint
- gender_hint
- accessory
- bag
- hat

※ 실제 매칭 로직은 CLIP/후처리에서 결정하며,
DSL은 의미적 조건 표현만 담당한다.

### 3.5 confidence (필수)
- 파서가 판단한 결과 신뢰도 (0~1)
- 중앙/운영 참고 지표

### 3.6 notes (선택)
- 파싱 경고, fallback 사유, 보정 로그

---

## 4. 설계 결정 사항

- DSL은 탐색 의도 표현용이며 점수/임계값을 포함하지 않는다
  → 성공 판정은 Story 1-2(Event 기준)에서만 수행
- 단일 target + 다중 clauses 구조 유지
- bbox, frame_id 등 비전 결과는 DSL에 포함하지 않는다

---

## 5. 예시

{
  "schema_version": "text_query_v1",
  "raw_text": "a child wearing a red jacket",
  "target": "person",
  "clauses": [
    { "type": "upper_color", "value": "red" },
    { "type": "age_hint", "value": "child" }
  ],
  "confidence": 0.82,
  "notes": ""
}
