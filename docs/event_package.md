# Event Package v1 (Story 1-3)

중앙 업로드(5-2/5-3)를 위한 **이벤트 패키지(clip + meta + optional thumb)** 최소 규격을 고정한다.
본 문서는 “코드 변경 최소화 + 스펙 SSOT”를 목표로 한다.

---

## 0. 결정사항(권장안 적용)

### 시간 필드 분리 (필수)
- event_start_ts_ms / event_end_ts_ms  
  → 텍스트 조건이 만족된 **의미적 이벤트 구간**
- clip_start_ts_ms / clip_end_ts_ms  
  → 실제 저장된 **mp4 구간(pre/post 포함)**  
※ 이유: 링버퍼로 인해 clip 구간이 event 구간보다 넓어질 수 있으므로, 인덱싱과 재생 범위를 분리한다.

### 식별자 필수화
- camera_id: **필수**
- device_id: optional (권장)
※ 이유: 중앙은 meta.json만으로 카메라 단위 인덱싱/필터링이 가능해야 한다.

### source 정보는 식별자 중심
- source.uri: optional (로컬/디버그 용도)
- 중앙 기준 키: camera_id + segment_id
※ 이유: RTSP URL/로컬 경로는 보안·환경 의존성이 크다.

### event_id 생성 방식
- 엣지에서 ULID 또는 UUID 생성
※ 이유: 충돌/중복 방지 + 재시도 시 멱등성 보장 + 구현 단순성

---

## 1. 이벤트 패키지 구성

이벤트 1건은 아래 파일 묶음으로 구성된다.

event_<event_id>/
- meta.json        (필수)
- clip.mp4         (필수)
- thumb.jpg        (선택)

---

## 2. meta.json 필수 필드

### 식별 정보
- schema_version: "event_package_v1"
- event_id
- camera_id
- device_id (optional)
- track_id

### 시간 정보 (epoch ms)
- event_start_ts_ms
- event_end_ts_ms
- clip_start_ts_ms
- clip_end_ts_ms
- created_ts_ms

### source
- source.camera_id
- source.uri (optional)
- source.segment (optional)
  - segment_id
  - segment_uri
  - segment_start_ts_ms
  - segment_end_ts_ms
  - event_offset_start_ms
  - event_offset_end_ms

### query
- text_filter_enabled
- raw_text (optional)
- normalized_text (optional)
- dsl (optional)

### match (Story 1-2 기준)
- match_score
- criteria
  - start_threshold
  - start_min_duration_ms
  - cooldown_ms
  - end_on_track_lost
- decision (optional)

### artifacts
- clip.filename ("clip.mp4")
- clip.duration_ms (optional)
- clip.fps (optional)
- clip.width / height (optional)
- thumb (optional)

---

본 스키마는 **필드 추가만 허용**하며, breaking change는 schema_version 증가로만 수행한다.
