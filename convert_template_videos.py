import cv2
import os
from pathlib import Path

def convert_to_h264(input_path, output_path):
    print(f"Converting: {input_path} -> {output_path}")
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        print(f"Error: Could not open {input_path}")
        return False

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    # H.264 (avc1) codec for web compatibility
    fourcc = cv2.VideoWriter_fourcc(*'avc1')
    out = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

    if not out.isOpened():
        print("Error: Could not create VideoWriter with avc1. Trying alternate (H264)...")
        fourcc = cv2.VideoWriter_fourcc(*'H264')
        out = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

    if not out.isOpened():
        print("Error: Both avc1 and H264 failed. Check OpenCV installation.")
        return False

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        out.write(frame)

    cap.release()
    out.release()
    print("Done.")
    return True

template_clips_dir = Path(r"c:\Users\SSAFY\Desktop\PJT\S14P11B101\app\backend\FastAPI\storage\candidates\template\clips")

for clip_file in template_clips_dir.glob("*.mp4"):
    temp_path = clip_file.with_suffix(".temp.mp4")
    if convert_to_h264(clip_file, temp_path):
        os.remove(clip_file)
        os.rename(temp_path, clip_file)
        print(f"Successfully updated: {clip_file.name}")
    else:
        if temp_path.exists():
            os.remove(temp_path)
