# Text Query DSL v1 Spec (Story 3-1)

## 목적
자연어 raw_text를 엣지 내부 표준 DSL(JSON v1)로 변환하여,
- 텍스트 임베딩 생성(Story 3-3)
- 이벤트 메타 기록(향후)
- 파싱 안정성/테스트 용이성
을 확보한다.

## 최상위 JSON 구조 (v1)
필수 필드:
- schema_version: "v1"
- raw_text: 사용자 원문
- target: "person"
- clauses: 조건 배열
- confidence: 0~1
- notes: 파서 노트(에러/보정 기록)

예시(JSON):

    {
      "schema_version": "v1",
      "raw_text": "빨간 후드에 청바지 입은 어린이 찾아줘",
      "target": "person",
      "clauses": [
        {"type": "must", "key": "top.color", "op": "eq", "value": "red"},
        {"type": "should", "key": "bottom.type", "op": "eq", "value": "jeans"},
        {"type": "should", "key": "age_hint", "op": "eq", "value": "child"}
      ],
      "confidence": 0.85,
      "notes": []
    }

## Clauses 정의
- type: must | should
- key: 아래 화이트리스트 중 하나
- op: v1에서는 eq만 허용 (간단/안정 우선)
- value: 문자열(정규화된 값)

## Key 화이트리스트 (v1)
- top.color
- top.type
- bottom.color
- bottom.type
- item
- age_hint

참고:
- v1은 단순히 시작한다.
- color는 영문 기본색(예: red/black/white/blue/green/yellow/gray/brown/pink/purple/orange)로 정규화한다.
- type은 hoodie/coat/jacket/shirt/pants/jeans/shorts/skirt 등 최소 셋으로 시작한다.
- item은 bag/backpack/hat/cap/hood/phone/umbrella 등 최소 셋으로 시작한다.
- age_hint는 child/adult/elder로 시작한다.

## 규칙 (Parser Contract)
- JSON만 출력 (마크다운/설명 금지)
- must <= 2
- key는 화이트리스트 밖이면 제거 또는 notes에 기록
- op는 eq만 허용
- value는 정규화(normalize)한다
- 실패 시 fallback JSON 반환(clauses=[])

## 성공 기준 (Story 3-1)
- Schema 검증 100% 통과(테스트 케이스 기준)
- JSON 추출 실패/스키마 실패 시 재시도 1회 후 fallback
