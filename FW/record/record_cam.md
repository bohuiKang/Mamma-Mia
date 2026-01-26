녹화시작
```
python3 record_cam.py record \
  --device /dev/video0 \
  --cam-id cam01 \
  --root /mnt/ssd/cam01 \
  --mode auto \
  --width 1920 --height 1080 --fps 15 \
  --segment-seconds 300 \
  --retention-days 7

```

클립추출 - 시간 범위로
```
python3 record_cam.py extract \
  --root /mnt/ssd/cam01 \
  --cam-id cam01 \
  --start "2026-01-26T03:00:00+09:00" \
  --end   "2026-01-26T03:07:30+09:00" \
  --out /mnt/ssd/cam01/clips/clip_0300_030730.mp4

```