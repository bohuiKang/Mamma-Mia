# Modular CCTV (no-AI)

## Run (record)
```bash
python record_cam.py record --device /dev/video0 --root /mnt/cctv/cam01
```

## Run (extract)
```bash
python record_cam.py extract --root /mnt/cctv/cam01 --cctv_id cam01 \
  --start "2026-01-28T10:00:00+09:00" --end "2026-01-28T10:03:00+09:00" \
  --out /tmp/out.mp4
```
# 0. web cam 사양
```bash
v4l2-ctl -d /dev/video0 --list-formats-ext
```
```bash
ioctl: VIDIOC_ENUM_FMT
        Type: Video Capture

        [0]: 'MJPG' (Motion-JPEG, compressed)
                Size: Discrete 1920x1080
                        Interval: Discrete 0.033s (30.000 fps)
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 1280x720
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 800x600
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 640x480
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 640x360
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 1920x1080
                        Interval: Discrete 0.033s (30.000 fps)
                        Interval: Discrete 0.033s (30.000 fps)
        [1]: 'YUYV' (YUYV 4:2:2)
                Size: Discrete 1920x1080
                        Interval: Discrete 0.200s (5.000 fps)
                Size: Discrete 1280x720
                        Interval: Discrete 0.100s (10.000 fps)
                Size: Discrete 800x600
                        Interval: Discrete 0.050s (20.000 fps)
                Size: Discrete 640x480
                        Interval: Discrete 0.033s (30.000 fps)
                Size: Discrete 640x360
                        Interval: Discrete 0.033s (30.000 fps)
```
raw에서 1280 720에서 10fps라서 raw_fps 낮춰주는 작업 필요



# 1. config
CSI(라즈베리 파이 카메라 센서) 면 다른 방식을 사용 해야함 `nvarguscamerasrc`를 써서 device 의미가 없을 수 있음.

설정 객체 불변으로 만들었습니다.
런타임 중에 설정이 바뀌면 문제가 생기긱 때문에
`@dataclass(frozen=True)`로 만들어 줬습니다.


# 2. gst - pipeline
detect_mode_v412() -> H264/MJPG가 포함되지 않으면 raw로 떨어짐 정상 fallback
문제 : H264 지원 웹캠이어도 실제로는 해상도/ 프레임 조합에 따라 H264가 안되는 경우인 경우 있을 가능성 있음

out은
```bash
v4l2-ctl -d /dev/video0 --list-formats-ext
```
와 같음
`stderr=subprocess.STDOUT` -> 에러 출력도 stdout으로 합쳐서 같이 받아옴
실패/ 경고 포함 전체 출력을 한번에 문자열로 다 받기 가능


```
sink = (
        "h264parse config-interval=1 ! " # H.265 스트림을 parse 해주는 요소, 
        "video/x-h264,stream-format=avc,alignment=au ! " # caps 필터, 형태를 강제하는 역할 
        f"splitmuxsink name=smux muxer-factory=mp4mux " # 파일 저장, 분할 담당
        f"max-size-time={max_size_time_ns} " # 시간을 넘으면 새 파일로 분할
        "max-size-bytes=0 send-keyframe-requests=true "
        f'location="{fallback_location}"'
    )
```
**H.264 스트림을 정리 → MP4로 포장 → 10초(또는 설정값)마다 파일로 쪼개 저장**
- `config-interval=1`는 sps/pps 같은 디코딩에 필요한 헤더 정보를 주기적으로 넣어주는 설정
- `stream-format=avc` MP4 컨테이너가 선호하는 H.264 포맷(AVCC)형태로 맞추기
- `alignment=au` 데이터가 Acess Unit(프레임 단위)로 정렬되도록 강제해서 mux/분할이 안정적, 깨짐 방지
- `muxer-factory=mp4mux` 내부에서 MP4로 포장하는 muxer를 mp4mux로 사용
- `max-size-bytes=0` 용량 기준 분할은 끄기
- `send-keyframe-requests=true` 키프레임에서 자르기, splitmuxsink가 “키프레임 하나 보내줘” 요청을 upstream 날릴 수 있게 해주는 옵션 -> 세그먼트 시작이 깨지거나 재생이 불안정 해지는걸 줄여줌


`key-int-max={cfg.source_native_fps*2}` 최대 키 프레임 간격 2초로 잡음
`bframes=0` 지연 줄이고 실시간성 높임 



```bash
b101@b101-desktop:~$ gst-launch-1.0 -e v4l2src device=/dev/video0 do-timestamp=true ! videoconvert ! fakesink
Setting pipeline to PAUSED ...
Pipeline is live and does not need PREROLL ...
Pipeline is PREROLLED ...
Setting pipeline to PLAYING ...
New clock: GstSystemClock
Redistribute latency...
^Chandling interrupt.
Interrupt: Stopping pipeline ...
EOS on shutdown enabled -- Forcing EOS on the pipeline
Waiting for EOS...
Got EOS from element "pipeline0".
EOS received - stopping pipeline...
Execution ended after 0:00:19.872043944
Setting pipeline to NULL ...
Freeing pipeline ...
```
카메라 정상 작동 확인 (fakesink-> 저장 안하고 버림)

```bash
mkdir -p ~/segtest
gst-launch-1.0 -e v4l2src device=/dev/video0 do-timestamp=true ! \
  image/jpeg,width=1280,height=720 ! jpegdec ! videoconvert ! \
  videorate ! video/x-raw,framerate=15/1 ! \
  x264enc tune=zerolatency speed-preset=superfast bitrate=1500 key-int-max=30 bframes=0 ! \
  h264parse config-interval=1 ! video/x-h264,stream-format=avc,alignment=au ! \
  splitmuxsink muxer-factory=mp4mux max-size-time=10000000000 max-size-bytes=0 send-keyframe-requests=true \
  location=~/segtest/seg_%05d.mp4
```
세그먼트 저장 확인- 파이프라인 구성중 sink가 잘 작동하는지 떼어내어서 확인

```bash
ffprobe -hide_banner -loglevel error \
  -show_entries format=duration:stream=codec_name,avg_frame_rate,width,height \
  -of default=nk=1:nw=1 \
  ~/segtest/seg_00000.mp4
```
```
b101@b101-desktop:~$ ffprobe -hide_banner -loglevel error -show_entries format=duration:stream=codec_name,avg_frame_rate,width,height -of default=nk=1:nw=1 ~/segtest/seg_00000.mp4
h264 # codec
1280 # 해상도
720
15/1 # 저장 fps
10.000000 # 정확히 10초
```
**“30fps MJPEG 입력 → 15fps로 정규화 → H.264로 인코딩 → MP4로 mux → 10초 split”**

```bash
python3 - <<'PY'
from fw_config import Config
from gst.pipelines import resolve_mode, build_record_pipeline

cfg = Config(
    device="/dev/video0",
    mode="auto",
    width=1280, height=720,
    fps=15, raw_fps=10,
    segment_seconds=10,
    bitrate_kbps=1500,
)

print("resolved_mode =", resolve_mode(cfg))
print(build_record_pipeline(cfg, session_dir="/home/b101/segtest_py"))
PY
```
올바른 파이프라인 문자열 생성하는지 확인
이후 gst-launch로 파이프라인 동작 확인 완료

# 3. recorder 

## utils/ log.py
프로그램 실행중 기록 하는 도구-일단 정리해봄

## utils/time.py
시간 관련 정리

## db.schema.py
`cctv_id` : 카메라 id
`session` : 녹화 실행한 구간 느낌 , 서비스 재시작 재부팅 하는 경우에 session 없으면 재시작 전/후 파일이 섞여서 추적이 어려움
`fragment_id` : 조각난 파일 번호
`source_path UNIQUE` : 파일 경로 (유일키로 사용하기 좋음
)
`segment_start_ts_ms`, `segment_end_ts_ms` : 세그먼트 시작시간 끝시간
`start_iso`, `end_iso`: 사람이 확인하기 쉬운 문자열
`start_pts_ns`,`end_pts_ns` : 영상 스트림 내부 시간축에서 어디인지
`duration_ms` : 세그먼트의 시간 (길이)
`file_size_bytes` : 저장공간
`mode, width, height, fps, bitrate`: 세그먼트의 “인코딩 조건” 기록
`deleted_at_ms`,  `delete_reason` : 삭제 시각, 삭제 이유

그 뒤에는 검색에 유용하게 사용하기 위한 정렬된 인덱스 구조 만들기

## db/repo.py
Recorder가 만든 세그먼트(mp4 파일) 정보를 SQLite segments 테이블에 넣고, 업데이트하고, 검색/삭제 후보를 뽑아주는 DB 접근 레이어(Repository)

Recorder는 “GStreamer 이벤트/파일 생성”을 담당하고, Repo는 “DB에 기록/조회”를 담당해서 책임을 분리한 구조.

- repo에 self.conn.execute에 INSERT OR IGNORE인데 
OR IGNORE인 이유 source_path가 UNIQUE라서 중복 insert 시 오류가 날 수 있음 -> 이때 서비스가 죽지 않게 하는 방어로 작용 

query_overlap이 핵심 - 조회의 핵심

영상 검색시 닫힌 세그먼트 (녹화 완료된 세그먼트)에서만 탐색
최신 영상은 latest_closed 함수 이용해서 검색 가능

DiskStats: free_percent / free_gb 두 값을 담는 “결과 타입”

disk_free_stats(path): 해당 경로가 속한 디스크의 현재 여유 공간을 계산해서 반환하는 함수

## on_bus_message() GStreamer 파이프라인에서 발생하는 “이벤트/상태/에러”를 한 곳에서 받아 처리하는 콜백

ERROR
EOS
ELEMENT(특정 엘리먼트가 올리는 커스텀 메시지: splitmuxsink fragment-opened/closed 등)
처리

## bus watch + message 콜백 연결
파이프라인에서 ERROR/EOS/fragment-opened 같은 이벤트를 받기 위해 연결.

## bus message에 대해서
파이프라인 내부에서 발생하는 각종 이벤트/상태/오류를 외부(앱)로 전달하는 통신 채널

## import gi
gi는 PyGObject(GObject Introspection) 바인딩이고, GStreamer를 파이썬에서 쓰기 위해
```
gi.require_version("Gst", "1.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gst, GLib
```
이거는 GStreamer(Gst)와 GLib 이벤트루프(GLib) 모듈 가져오는 거