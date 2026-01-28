```
sudo apt-get update
sudo apt-get install -y \
  gstreamer1.0-tools \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
  gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
  gstreamer1.0-libav \
  python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 \
  v4l-utils sqlite3 ffmpeg
```

update는 패키지 목록만 갱신 -> 재부팅 필요가 없음.

sd로 Jetson 부팅 했으면 루트 파일 시스템으로 이미 마운트 되어있는 상태라서 추가 "SD 마운트" 필요 없음.
```
# bash
# 확인 방법
df -h /
```

```
sudo mkdir -p /mnt/cctv/cam01
sudo chown -R $USER:$USER /mnt/cctv
# 관리자 권한으로 폴더 소유권 변경
```

웹캡 인식 확인
```
ls -l /dev/video0
v4l2-ctl -d /dev/video0 --all
```

/dev/video0 는 리눅스 커널이 카메라 인식했을 때 자동으로 생성하는 디바이스 파일

그 카메라가 지원하는 출력 포맷(H264/MJPG/YUYV 등), 해상도, fps 목록을 보여줌

mode=auto가 무엇을 선택할지(또는 강제 설정할지)를 결정

```
# record_cam.py에서
ass Config:
  mode: str = "auto"              # auto|h264|mjpeg|raw
```

GStreamer 요소 존재 확인
```
gst-inspect-1.0 splitmuxsink
gst-inspect-1.0 x264enc
gst-inspect-1.0 v4l2src
```
```
# 실제 실행 코드
gst-inspect-1.0 splitmuxsink >/dev/null && echo "splitmuxsink OK"
gst-inspect-1.0 v4l2src >/dev/null && echo "v4l2src OK"
gst-inspect-1.0 x264enc >/dev/null && echo "x264enc OK"
python3 -c "import gi; gi.require_version('Gst','1.0'); from gi.repository import Gst; print('Python GI OK')"
v4l2-ctl --version

```


```
python3 -c "import gi; gi.require_version('Gst','1.0'); from gi.repository import Gst; print('OK')"
```

```
sqlite3 /mnt/ssd/cam01/metadata.sqlite3 \
"select opened_at, closed_at, file_size_bytes, delete_reason, segment_path from segments order by id desc limit 5;"

```

```
python3 record_cam.py \
  --device /dev/video0 \
  --cam-id cam01 \
  --root /mnt/cctv/cam01 \
  --mode auto \
  --width 1920 --height 1080 --fps 15 \
  --segment-seconds 300 \
  --retention-days 7 \
  --bitrate-kbps 3000 \
  --min-free-percent 10 \
  --min-free-gb 5

```

python3 record_cam.py
→ Python으로 record_cam.py 실행

--device /dev/video0
→ 사용할 USB 웹캠 장치(보통 첫 번째 웹캠이 /dev/video0)

--cam-id cam01
→ 카메라 식별자(메타데이터 DB에 기록되는 값)

--root /mnt/ssd/cam01
→ 영상 파일과 DB를 저장할 루트 폴더
(예: /mnt/ssd/cam01/20260126_043000/seg_...mp4 형태로 쌓임)

--mode auto
→ 웹캠 포맷을 자동 감지해서

H.264 출력 가능이면 재인코딩 없이 저장

아니면 MJPEG/RAW이면 x264로 인코딩
로 선택

--width 1920 --height 1080 --fps 15
→ 해상도/프레임 설정

--segment-seconds 300
→ 5분(300초) 단위로 영상 파일을 자동 분할 저장

--retention-days 7
→ 7일 지난 파일은 자동 삭제(보관 정책)

--bitrate-kbps 3000
→ MJPEG/RAW 모드에서 H.264로 인코딩할 때 목표 비트레이트(3Mbps)

--min-free-percent 10
→ 디스크 남은 용량이 10% 미만이면, 오래된 영상부터 강제 삭제(안전장치)

--min-free-gb 5
→ 디스크 남은 용량이 5GB 미만이어도 강제 삭제(안전장치)