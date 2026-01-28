# Modular CCTV (no-AI)

## Run (record)
```bash
python record_cam.py record --device /dev/video0 --root /mnt/cctv/cam01
```

## Run (extract)
```bash
python record_cam.py extract --root /mnt/cctv/cam01 --cam-id cam01 \
  --start "2026-01-28T10:00:00+09:00" --end "2026-01-28T10:03:00+09:00" \
  --out /tmp/out.mp4
```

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


`key-int-max={cfg.fps*2}` 최대 키 프레임 간격 2초로 잡음
`bframes=0` 지연 줄이고 실시간성 높임 