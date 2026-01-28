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