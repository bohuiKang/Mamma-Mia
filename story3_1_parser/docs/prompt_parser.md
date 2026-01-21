# Parser Prompt Contract (Qwen) - Story 3-1

## 목표
입력 자연어를 Text Query DSL v1(JSON)로 변환한다.

## 출력 규칙(절대)
- 출력은 JSON 객체 1개만
- 마크다운 금지
- 설명/코멘트/추가 텍스트 금지
- 반드시 스키마 필드를 포함

## 제한
- target은 person 고정
- op는 eq만
- must는 최대 2개
- key는 화이트리스트만 사용

## Few-shot 예시 (요약)
입력: "검정 코트에 가방 멘 사람"
출력: top.color=black, top.type=coat, item=bag

입력: "모자 쓴 사람 찾아줘"
출력: item=hat

입력: "파란 상의 입은 아이"
출력: top.color=blue, age_hint=child

## 실패 시 리프롬프트
- You included non-JSON text. Output ONLY a valid JSON object conforming to the schema.
