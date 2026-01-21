# Parser Failure Policy (Story 3-1)

## 목적
모델 출력이 깨져도 시스템이 안정적으로 동작하도록 한다.

## 단계
1) 1차 생성
2) JSON 추출 실패 또는 JSON 파싱 실패 시 -> 리프롬프트 1회
3) 스키마 검증 실패 시 -> auto-fix(정규화/화이트리스트/규칙 적용) -> 재검증
4) 2회 시도 후에도 실패하면 fallback 반환

## fallback JSON (v1)
아래 구조로 반환한다.

    {
      "schema_version": "v1",
      "raw_text": "<원문>",
      "target": "person",
      "clauses": [],
      "confidence": 0.0,
      "notes": ["parse_failed_fallback"]
    }

## notes 기록 규칙 (예시)
- removed_unknown_key:<key>
- downgraded_must_to_should
- invalid_json_extracted
- schema_validation_failed
