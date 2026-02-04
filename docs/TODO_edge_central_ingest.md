# Edge → Central AI ingest TODO

## Done
- 중앙 AI ingest multipart 업로더 구현 (metadata/thumbnail/clip)
- retry(backoff) + timeout + 100MB guard

## Blocked (infra)
- 현재 endpoint 호출 시 307 + JS 챌린지 페이지 발생
- /api/v1/ingest 경로 WAF/봇 보호 예외 처리 필요
  - 목표: 서버-서버 호출에서 200/4xx/5xx 직접 응답

## Next
1) Web→Edge start API에서 Authorization 토큰 저장 → 업로더에 전달
2) upload_queue pending 소비 worker/run_once 연결
3) thumb/clip 필수 정책 확정 후 enqueue 단계 반영
4) 실서버에서 ingest_id 수신 확인 + 로그/에러 처리 정리
