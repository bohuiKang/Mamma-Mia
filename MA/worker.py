import redis
import json
import time
import base64
import requests
import numpy as np
import cv2  # 이미지 처리를 위해 추가

from siglip import SigLIPFilter
from reid import ReIDExtractor
from config import settings # 설정 불러오기

# Redis 연결
# - rd: 스트림/문자열 조회용 (decode_responses=True => msg_data가 str dict)
# - rd_bin: 바이너리(GET/SET/HSET bytes) 조회/저장용 (decode_responses=False => bytes)
rd = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=True
)
rd_bin = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=False
)

def now_ms() -> int:
    return int(time.time() * 1000)

def crop_image_from_bytes(image_bytes: bytes, bbox_list):
    """JPEG bytes + bbox[x1,y1,x2,y2] -> cropped(np.ndarray BGR)"""
    try:
        # 1) 이미지 디코딩 (JPEG bytes -> BGR ndarray)
        nparr = np.frombuffer(image_bytes, np.uint8)
        full_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if full_image is None:
            print("   ❌ [Crop] image decode failed")
            return None
        
        if not isinstance(bbox_list, list) or len(bbox_list) != 4:
            print(f"   ❌ [Crop] invalid bbox format: {bbox_list!r}")
            return None

        # 2) bbox 파싱: b"[x1,y1,x2,y2]" -> list[int]
        x1, y1, x2, y2 = bbox_list
        #    안전하게 int 변환
        x1, y1, x2, y2 = int(float(x1)), int(float(y1)), int(float(x2)), int(float(y2))

        # 3) 좌표 유효성 검사 & 클리핑
        h, w = full_image.shape[:2]
        x1 = max(0, min(w, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h, y1))
        y2 = max(0, min(h, y2))

        if x1 >= x2 or y1 >= y2:
            print(f"   ❌ [Crop] invalid clipped bbox: {(x1,y1,x2,y2)}")
            return None
        
        # 4) Crop
        cropped = full_image[y1:y2, x1:x2]
        if cropped.size == 0:
            print("   ❌ [Crop] empty crop")
            return None
        return cropped

    except Exception as e:
        print(f"   ❌ [Crop Error] {e}")
        return None

def _ensure_processing_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """안전장치: TTL이 없는 키(-1)에만 처리중 TTL을 부여(워커 다운 시 무한 적재 방지)."""
    try:
        ttl = rd.ttl(event_key)
        # -2: key 없음, -1: expire 없음, >=0: 남은 TTL(sec)
        if ttl == -1:
            sec = int(settings.EVENT_PROCESSING_TTL_SEC)
            with rd.pipeline() as p:
                p.expire(event_key, sec)
                p.expire(thumb_key, sec)
                p.expire(clip_key, sec)
                p.execute()
    except Exception as e:
        print(f"   ⚠️ [TTL] processing ttl set failed: {e}")


def _delete_event_keys(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 미달: event + thumb + clip 모두 삭제"""
    with rd.pipeline() as p:
        p.delete(event_key)
        p.delete(thumb_key)
        p.delete(clip_key)
        p.execute()


def _extend_match_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 이상(유사도 판정 결과 통과): 1일 TTL로 연장 (event + thumb + clip)"""
    sec = int(settings.EVENT_MATCH_TTL_SEC)
    with rd.pipeline() as p:
        p.expire(event_key, sec)
        p.expire(thumb_key, sec)
        p.expire(clip_key, sec)
        p.execute()


def _record_backend_attempt(event_key: str, ok: bool, err: str | None = None):
    """백엔드 전송 시도/결과를 event hash에 남김(운영 디버깅용)."""
    try:
        ts = now_ms()
        if ok:
            rd.hset(event_key, mapping={
                "backend_last_ok_ms": str(ts),
                "backend_last_error": "",
            })
        else:
            try:
                rd.hincrby(event_key, "backend_attempts", 1)
            except Exception:
                rd.hset(event_key, mapping={"backend_attempts": "1"})
            rd.hset(event_key, mapping={
                "backend_last_try_ms": str(ts),
                "backend_last_error": (err or "")[:500],
            })
    except Exception as e:
        print(f"   ⚠️ [BACKEND] record attempt failed: {e}")


def _record_clip_status(event_key: str, clip_ok: bool, reason: str = ""):
    """ clip 존재/전송 여부를 event hash에 기록."""
    try:
        rd.hset(event_key, mapping={
            "clip_available": "1" if clip_ok else "0",
            "clip_note": (reason or "")[:200],
        })
    except Exception as e:
        print(f"   ⚠️ [CLIP] record status failed: {e}")


def send_to_backend(metadata, event_uid, siglip_score, img_binary, clip_binary=None, ingest_ts_ms=None) -> bool:
    """
      - 백엔드 전송 실패 시 ACK 정책을 분리
        * BACKEND_RETRY_VIA_PENDING=True  -> False 반환(ACK 금지 → pending으로 남겨 재시도)
        * BACKEND_RETRY_VIA_PENDING=False -> True 반환(ACK → 유실 허용)
      - event:{uid} hash에 전송 시도/실패 로그 기록
    """
    # 메타데이터 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "search_id": metadata.get("search_id"),
        "clip_start_time": metadata.get("clip_start_time"),
        "clip_end_time": metadata.get("clip_end_time"),
        "duration_sec": metadata.get("duration_sec"),
        "priority": metadata.get("priority"),
        "siglip_score": siglip_score,
    }
    if ingest_ts_ms is not None:
        payload["ingest_ts_ms"] = ingest_ts_ms

    # 파일 전송
    files = {"web_image_path": (f"image.jpg", img_binary, "image/jpeg")}
    if clip_binary:
        files["web_clip_path"] = (f"clip.mp4", clip_binary, "video/mp4")

    event_key = f"event:{event_uid}"

    try:
        resp = requests.post(
            settings.BACKEND_URL,
            data={"payload": json.dumps(payload)},
            files=files, 
            timeout=float(settings.BACKEND_TIMEOUT_SEC),
            )
        if 200 <= resp.status_code < 300:
            print(f"   ✅ Backend response: {resp.status_code}")
            _record_backend_attempt(event_key, ok=True)
            return True

        msg = f"HTTP {resp.status_code}"
        print(f"   ⚠️ Backend non-2xx: {msg}")
        _record_backend_attempt(event_key, ok=False, err=msg)
        return (not settings.BACKEND_RETRY_VIA_PENDING)
    
    except Exception as e:
        print(f"   ⚠️ Backend send failed: {e}")
        _record_backend_attempt(event_key, ok=False, err=str(e))
        return (not settings.BACKEND_RETRY_VIA_PENDING)


def _create_group_if_needed(stream: str, group: str):
    """스트림 컨슈머 그룹을 없으면 생성. (MKSTREAM=True)"""
    try:
        rd.xgroup_create(name=stream, groupname=group, id="$", mkstream=True)
        print(f"✅ Created consumer group: stream={stream}, group={group}")
    except redis.ResponseError as e:
        if "BUSYGROUP" in str(e):
            return
        raise


def _autoclaim_pending(stream: str, group: str, consumer: str, idle_ms: int, count: int):
    """오래 idle된 pending 메시지를 자동 회수(재처리)."""
    try:
        next_id, claimed = rd.xautoclaim(stream, group, consumer, idle_ms, "0-0", count=count)
        return claimed
    except Exception as e:
        print(f"   ⚠️ [AUTOCLAIM] failed stream={stream}: {e}")
        return []


def _process_one_event(siglip, reid, stream_name: str, msg_id: str, msg_data: dict):
    """메시지 1건 처리. 성공 시 True(ack), 실패 시 False(미ack -> pending 유지)."""
    try:
        # 1) Redis Stream 읽기 시 판정된 stream_name에 따라 priority 할당
        priority_code = 1 if stream_name == settings.STREAM_REALTIME else 2

        # stream에는 event_uid 와 ingest_ts_ms 존재
        event_uid = msg_data.get("event_uid")
        if not event_uid:
            print("   ⚠️ missing event_uid in stream msg")
            return True

        ingest_ts_ms = msg_data.get("ingest_ts_ms")
        if ingest_ts_ms is not None:
            try:
                ingest_ts_ms = int(ingest_ts_ms)
            except Exception:
                ingest_ts_ms = None

        event_key = f"event:{event_uid}"
        thumb_key = f"eventbin:{event_uid}:thumb"
        clip_key = f"eventbin:{event_uid}:clip"

        print(f"\n✅ Task: {event_uid} (stream={stream_name}, msg_id={msg_id})")

        # 2) 안전장치 TTL: TTL이 없다면 처리중 TTL을 부여(워커 다운 시 무한 적재 방지)
        _ensure_processing_ttl(event_key, thumb_key, clip_key)

        # 3) event meta 조회 (문자열 hash)
        meta = rd.hgetall(event_key)
        if not meta:
            print(f"   ⚠️ meta missing => delete all keys: {event_key}")
            # meta가 없는데 바이너리만 남아 있을 수 있으니 유실/불일치 방지를 위해 같이 삭제
            _delete_event_keys(event_key, thumb_key, clip_key)
            return True

        # 4) thumb 바이너리 조회 (GET)
        # encode()는 redis-py에서 bytes 키를 쓰기 위해 key 문자열을 bytes로 변환하는 것.
        # clip은 SigLIP 통과 후에만 필요하므로, 먼저 thumb만 GET
        img_binary = rd_bin.get(thumb_key.encode())

        if not img_binary:
            print(f"   ⚠️ thumb missing => delete all keys: {thumb_key}")
            _delete_event_keys(event_key, thumb_key, clip_key)
            return True
        
        # 5) bbox 구성 (meta에 x1,y1,x2,y2가 문자열로 저장된다는 전제
        try:
            bbox = [
                float(meta.get("x1", "0")),
                float(meta.get("y1", "0")),
                float(meta.get("x2", "0")),
                float(meta.get("y2", "0")),
            ]
        except Exception:
            bbox = [0, 0, 0, 0]

        # 6) search_id -> english_query 조회
        search_id = meta.get("search_id", "") or meta.get("searchId", "")
        if not search_id:
            print("   ⚠️ search_id missing (keep pending)")
            return False

        english_query = rd.hget(f"search:{search_id}", "english_query")
        if not english_query:
            print(f"   ⚠️ Query missing for search_id={search_id} (keep pending)")
            return False

        cropped = crop_image_from_bytes(img_binary, bbox)
        if cropped is None:
            # 7) crop 실패 시 관련 키 삭제
            _delete_event_keys(event_key, thumb_key, clip_key)
            return True

        # 8) SigLIP score
        siglip_score = siglip.get_score(cropped, english_query)
        print(f"   🔎 SigLIP siglip_score={siglip_score:.4f} (th={settings.SIGLIP_THRESHOLD})")

        # meta에 스코어 기록(문자열)
        rd.hset(event_key, mapping={
            "siglip_score": str(siglip_score),
            "siglip_query": str(english_query),
        })

        # 9) threshold 판정
        if siglip_score < settings.SIGLIP_THRESHOLD:
            print("   ❌ below threshold => delete event/meta/bin")
            _delete_event_keys(event_key, thumb_key, clip_key)
            return True

        # 10) ReID feature vector 추출 및 event hash에 저장
        vector = reid.extract(cropped)
        vector_bytes = reid.to_bytes(vector) if vector is not None else None
        if vector_bytes:
            # feature_vector는 event hash 안에 포함 (bytes 저장)
            rd_bin.hset(event_key.encode(), b"feature_vector", vector_bytes)
            # 백엔드/다른 소비자가 필요하면 base64 string도 함께 저장
            rd.hset(event_key, mapping={
                "feature_vector_b64": base64.b64encode(vector_bytes).decode("utf-8"),
            })

        # 11) 유사도 일정 점수 이상 => 1일 TTL 연장 (event + thumb + clip)
        _extend_match_ttl(event_key, thumb_key, clip_key)

        metadata = {
            "cctv_id": meta.get("cctv_id", meta.get("camera_id", "")),
            "search_id": search_id,
            "clip_start_time": meta.get("clip_start_time", ""),
            "clip_end_time": meta.get("clip_end_time", ""),
            "duration_sec": meta.get("duration_sec", ""),
            "priority": priority_code,
        }
        # 이제 통과했으므로, 백엔드 전송용 clip을 안전하게 가져오고, 없을 때 정책 분기
        clip_binary = rd_bin.get(clip_key.encode())
        if not clip_binary:
            _record_clip_status(event_key, clip_ok=False, reason="clip missing in redis")
            if settings.CLIP_REQUIRED:
                print("   ⚠️ clip missing & CLIP_REQUIRED=true => keep pending for retry")
                return False  # ACK 금지
            print("   ⚠️ clip missing => send image only (CLIP_REQUIRED=false)")
        else:
            _record_clip_status(event_key, clip_ok=True, reason="clip loaded")

        # 전송 성공 여부에 따라 ack 여부 결정
        return send_to_backend(metadata, event_uid, siglip_score, img_binary, clip_binary, ingest_ts_ms)

    except Exception as e:
        print(f"   ⚠️ process error: {e}")
        return False

def start_worker():
    # 1) 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(settings.SIGLIP_MODEL_PATH, device_id=0)
    reid = ReIDExtractor(settings.REID_WEIGHTS_PATH)
    
    g = settings.STREAM_GROUP
    c = settings.STREAM_CONSUMER

    s_rt = settings.STREAM_REALTIME
    s_past = settings.STREAM_PAST

    _create_group_if_needed(s_rt, g)
    _create_group_if_needed(s_past, g)

    print(f"🚀 AI Worker Started (XREADGROUP) group={g}, consumer={c}")
    print(f"   streams: {s_rt} (priority 1), {s_past} (priority 2)")
    print(f"   backend retry via pending: {settings.BACKEND_RETRY_VIA_PENDING}")
    print(f"   clip required: {settings.CLIP_REQUIRED}")

    # 워커(Worker)가 실시간으로 새로운 메시지를 읽는 도중에, 
    # "혹시 처리가 멈춘 채 방치된 메시지(Pending)가 있는지" 주기적으로 체크하기 위해 사용
    last_autoclaim_ts = 0.0         # 마지막으로 재처리(Claim) 작업을 수행한 시각을 기록하는 타임스탬프
    autoclaim_interval_sec = 5.0    # 재처리 확인 작업을 수행할 주기(5초)

    while True:
        try:
            # --- [자동 재처리 스케줄러] ---
            now = time.time()
            # 설정된 주기(autoclaim_interval_sec)마다 한 번씩 실행
            if now - last_autoclaim_ts >= autoclaim_interval_sec:
                last_autoclaim_ts = now
                idle = settings.STREAM_AUTOCLAIM_IDLE_MS
                cnt = settings.STREAM_AUTOCLAIM_COUNT

                # 실시간(s_rt) 및 과거(s_past) 스트림 모두 처리되지 않은(Pending) 메시지 회수 시도
                for stream in (s_rt, s_past):
                    # 다른 워커가 가져갔으나 완료 보고(ACK)가 없는 메시지의 소유권을 가져옴
                    claimed = _autoclaim_pending(stream, g, c, idle_ms=idle, count=cnt)
                    for mid, mdata in claimed:
                        # 회수한 메시지 재처리 수행
                        ok = _process_one_event(siglip, reid, stream, mid, mdata)
                        if ok:
                            # 성공 시 완료 보고(ACK)
                            rd.xack(stream, g, mid)

            # --- [새로운 메시지 읽기] ---
            # 1. 우선순위가 높은 실시간 스트림(s_rt) 먼저 확인
            resp = rd.xreadgroup(
                groupname=g, consumername=c,
                streams={s_rt: ">"},    # 아직 아무도 읽지 않은 신규 메시지 요청
                count=1, block=200      # 실시간 대응을 위해 짧게 대기(200ms)
            )
            # 2. 실시간 데이터가 없다면 과거 스트림(s_past) 확인
            if not resp:
                resp = rd.xreadgroup(
                    groupname=g, consumername=c,
                    streams={s_past: ">"},
                    count=1, block=1000 # 서버 부하 조절을 위해 조금 더 길게 대기(1s)
                )
            # 가져올 메시지가 없다면 다음 루프로 이동
            if not resp:
                continue

            # --- [이벤트 분석 및 처리] ---
            for stream_name, messages in resp:
                for msg_id, msg_data in messages:
                    # AI 모델(SigLIP, ReID)을 통한 이벤트 분석 실행
                    ok = _process_one_event(siglip, reid, stream_name, msg_id, msg_data)
                    if ok:
                        # 분석 완료 및 성공 시 Redis Stream에서 처리 완료 보고
                        rd.xack(stream_name, g, msg_id)

        except Exception as e:
            # 오류 발생 시 로그 출력 후 1초 대기하여 무한 루프 과부하 방지
            print(f"⚠️ Worker loop error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    start_worker()