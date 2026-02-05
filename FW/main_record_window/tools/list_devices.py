from __future__ import annotations
import os
import subprocess
import sys

# Ensure project root is on sys.path when running as a script.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from search.service import ensure_ffmpeg

def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")

def main():
    ensure_ffmpeg()
    # FFmpeg prints device list to stderr
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
        text=False, capture_output=True,
    )
    print(_decode_bytes(p.stderr))

if __name__ == "__main__":
    main()
