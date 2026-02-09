import json
import sys
import subprocess
import argparse
from pathlib import Path
from datetime import datetime, timezone, timedelta

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))

from fw_config import Config
from fw_db.schema import init_db, open_db
from fw_db.repo import SegmentRepo
from fw_utils.fw_time import epoch_ms, iso_kst
from search.service import ensure_ffmpeg, ffprobe_duration_sec

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi"}

# 파일 순회 하는 함수
def seed_from_dir(
    *,
    base_dir: Path,
    src_dir: Path,
    segment_seconds: int = 10,
) -> None:
    base_dir = Path(base_dir)
    src_dir = Path(src_dir).resolve()
    files = [p for p in src_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS]
    files.sort()  # 파일명 순서대로

    if not files:
        raise RuntimeError("지정한 폴더에 영상이 없습니다.")

    for p in files:
        segment_and_seed(
            base_dir=base_dir,
            src_video=p,
            segment_seconds=segment_seconds,
        )


def segment_and_seed(
    *,
    base_dir: Path,          # main_record_window 경로
    src_video: Path,         # 임의 원본 영상
    segment_seconds: int = 10,
) -> None:
    cfg = Config()
    base_dir = base_dir.resolve()
    src_video = src_video.resolve()

    # DB 경로: instance/edge_system.db
    db_path = base_dir.parent / "instance" / "edge_system.db"
    if not db_path.exists():
        conn = init_db(str(db_path))
        conn.close()

    # cctv_data 저장 경로
    root_dir = (base_dir / cfg.root_dir).resolve()
    session = datetime.now().strftime("import_%Y%m%d_%H%M%S_%f")
    session_dir = root_dir / session
    session_dir.mkdir(parents=True, exist_ok=True)

    ensure_ffmpeg()

    # 10초 단위 분할 저장
    # _00001 같은 번호를 붙여서 fragment_id 추정 가능하게 함
    out_pattern = str(session_dir / "seg_%Y%m%dT%H%M%S.mp4")
    cmd = [
        "ffmpeg", "-hide_banner", "-y",
        "-i", str(src_video),
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-f", "segment",
        "-segment_time", str(segment_seconds),
        "-reset_timestamps", "1",
        "-strftime", "1",
        out_pattern,
    ]
    r = subprocess.run(cmd, text=True, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{r.stderr}")

    # DB insert
    conn = open_db(str(db_path))
    repo = SegmentRepo(conn)

    # 기준 시간(현재)에서 10초씩 증가시키며 start/end 설정
    base_start_utc = datetime.now(tz=timezone.utc)

    seg_files = sorted(session_dir.glob("*.mp4"))
    for i, seg_path in enumerate(seg_files, start=1):
        st_utc = base_start_utc + timedelta(seconds=segment_seconds * (i - 1))
        start_ms = epoch_ms(st_utc)
        start_iso = iso_kst(st_utc)

        # 실제 파일 duration으로 end 계산(실패 시 10초 고정)
        dur_sec = ffprobe_duration_sec(str(seg_path)) or float(segment_seconds)
        end_ms = start_ms + int(dur_sec * 1000)
        end_iso = iso_kst(datetime.fromtimestamp(end_ms / 1000, tz=timezone.utc))

        repo.insert_open(
            cctv_id=cfg.cctv_id,
            session=session,
            fragment_id=i,
            path=str(seg_path),
            segment_start_ts_ms=start_ms,
            start_iso=start_iso,
            mode=cfg.mode,
            width=cfg.width,
            height=cfg.height,
            source_native_fps=cfg.source_native_fps,
            bitrate_kbps=cfg.bitrate_kbps,
            notes=json.dumps({"backend": "import", "src": str(src_video)}, ensure_ascii=False),
        )

        repo.update_close(
            str(seg_path),
            segment_end_ts_ms=end_ms,
            end_iso=end_iso,
            file_size_bytes=seg_path.stat().st_size,
            duration_ms=(end_ms - start_ms),
        )

    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--src-dir",
        default=r"C:\workspace\AIOT_project\dummy_data_team",
        help="dummy video directory path (default: C:\workspace\AIOT_project\dummy_data_team)",
    )
    args = parser.parse_args()

    seed_from_dir(
        base_dir=Path(__file__).resolve().parents[1],
        src_dir=Path(args.src_dir),
        segment_seconds=10,
    )
