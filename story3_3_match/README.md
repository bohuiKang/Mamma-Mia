# Story 3-3: Embedding-based Matching (Track-level)

- 입력: per-frame Track + CLIP raw score
- 처리: EMA + hit-streak로 track 단위 점수 안정화
- 출력: 텍스트 조건 만족 track_id(top-k)

crop 정책(Story 3-2) 없이 bbox crop(+pad)로 바로 붙일 수 있게 설계.
