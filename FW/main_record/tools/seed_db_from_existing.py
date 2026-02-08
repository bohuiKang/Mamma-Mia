#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterator, Optional, Tuple

# FW/main_record 기준으로 로컬 모듈 import 가능하게 경로 추가
BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from fw_config import Config
from fw_db.schema import init_db, open_db
from fw_db.repo import SegmentRepo
from fw_utils.fw_time import epoch_ms, iso_kst
from search.service import ffprobe_duration_sec

# 대상 영상 확장자
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi"}
# 파일명 패턴: seg_YYYYMMDDTHHMMSS+0900_00001.mp4
SEG_RE = re.compile(r"^seg_(\d{8}T\d{6}[+-]\d{4})_(\d+)$", re.IGNORECASE)


def iter_videos(root: Path) -> Iterator[Path]:
    # root 하위를 재귀 탐색해서 영상 파일만 yield
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS:
            yield p


def parse_name(p: Path) -> Tuple[Optional[datetime], Optional[int]]:
    # 파일명에서 시작 시각/fragment_id 파싱
    m = SEG_RE.match(p.stem)
    if not m:
        return None, None
    ts_str, fid_str = m.group(1), m.group(2)
    try:
        dt = datetime.strptime(ts_str, "%Y%m%dT%H%M%S%z")
        fid = int(fid_str)
        return dt, fid
    except Exception:
        return None, None


def duration_sec(path: Path, fallback_seconds: int, use_ffprobe: bool) -> float:
    # ffprobe로 길이 계산, 실패 시 fallback_seconds 사용
    if not use_ffprobe:
        return float(fallback_seconds)
    try:
        dur = ffprobe_duration_sec(str(path))
    except FileNotFoundError:
        return float(fallback_seconds)
    if dur <= 0:
        return float(fallback_seconds)
    return dur


def seed_from_root(
    *,
    base_dir: Path,
    cfg: Config,
    segment_seconds: int = 10,
    use_ffprobe: bool = True,
) -> None:
    # 이미 저장된 세그먼트를 스캔해 DB에 넣기 (재인코딩 없음)
    base_dir = base_dir.resolve()
    root_dir = Path(cfg.root_dir).expanduser().resolve()

    if not root_dir.exists():
        raise RuntimeError(f"root not found: {root_dir}")

    # DB 위치: FW/instance/edge_system.db
    db_path = base_dir.parent / "instance" / "edge_system.db"
    if not db_path.exists():
        conn = init_db(str(db_path))
        conn.close()

    conn = open_db(str(db_path))
    repo = SegmentRepo(conn)

    # 파일 리스트를 정렬해 결정적 처리
    files = sorted(iter_videos(root_dir))
    if not files:
        raise RuntimeError("no video files found under root")

    # fragment_id가 없을 때 세션별 증가 카운터
    per_session_counter: Dict[str, int] = {}

    for p in files:
        # 세션명은 상위 폴더명 기준
        session = p.parent.name if p.parent else "import"

        # 시작 시각: 파일명 파싱 우선, 실패 시 mtime(UTC) 사용
        dt_local, fid = parse_name(p)
        if dt_local is None:
            st_utc = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
        else:
            st_utc = dt_local.astimezone(timezone.utc)

        # fragment_id가 없으면 세션별 증가값 사용
        if fid is None:
            n = per_session_counter.get(session, 0) + 1
            per_session_counter[session] = n
            fid = n

        start_ms = epoch_ms(st_utc)
        start_iso = iso_kst(st_utc)

        # 길이 -> 종료 시각 계산
        dur_sec = duration_sec(p, segment_seconds, use_ffprobe)
        end_ms = start_ms + int(dur_sec * 1000)
        end_utc = datetime.fromtimestamp(end_ms / 1000, tz=timezone.utc)
        end_iso = iso_kst(end_utc)

        # DB insert (open) 후 종료 정보 업데이트
        repo.insert_open(
            cctv_id=cfg.cctv_id,
            session=session,
            fragment_id=fid,
            path=str(p),
            segment_start_ts_ms=start_ms,
            start_iso=start_iso,
            mode=cfg.mode,
            width=cfg.width,
            height=cfg.height,
            source_native_fps=cfg.source_native_fps,
            bitrate_kbps=cfg.bitrate_kbps,
            notes=json.dumps({"backend": "import-existing", "src": str(p)}, ensure_ascii=False),
        )

        repo.update_close(
            str(p),
            segment_end_ts_ms=end_ms,
            end_iso=end_iso,
            file_size_bytes=p.stat().st_size,
            duration_ms=(end_ms - start_ms),
        )

    conn.close()


if __name__ == "__main__":
    # CLI 엔트리
    base = Config()
    # 여기 root_dir / 뒤쪽을 영상 루트로 바꿀것
    parser = argparse.ArgumentParser(description="Seed DB from existing 10s segments on Jetson")
    parser.add_argument("--root", default= str(Path(base.root_dir)/2603), help="root directory that contains session folders")
    parser.add_argument("--cctv-id", default=base.cctv_id)
    parser.add_argument("--mode", default=base.mode)
    parser.add_argument("--width", type=int, default=base.width)
    parser.add_argument("--height", type=int, default=base.height)
    parser.add_argument("--source-native-fps", type=int, default=base.source_native_fps)
    parser.add_argument("--bitrate-kbps", type=int, default=base.bitrate_kbps)
    parser.add_argument("--segment-seconds", type=int, default=10, help="fallback duration if ffprobe is missing")
    parser.add_argument("--no-ffprobe", action="store_true", help="skip ffprobe and use segment-seconds")

    args = parser.parse_args()

    # DB에 넣을 메타정보만 오버라이드
    cfg = Config(
        cctv_id=args.cctv_id,
        root_dir=args.root,
        mode=args.mode,
        width=args.width,
        height=args.height,
        source_native_fps=args.source_native_fps,
        bitrate_kbps=args.bitrate_kbps,
    )

    seed_from_root(
        base_dir=Path(__file__).resolve().parents[1],
        cfg=cfg,
        segment_seconds=args.segment_seconds,
        use_ffprobe=(not args.no_ffprobe),
    )
