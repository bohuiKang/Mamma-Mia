from __future__ import annotations

from pathlib import Path
import re

TARGET = Path("hw_ai/clip/clip_writer.py")

NOTE_BLOCK = """\
    # NOTE:
    # - Default is mp4v for Windows compatibility (no OpenH264 dependency).
    # - If H.264 is required and environment supports it,
    #   fourcc can be set to "avc1" (may require OpenH264 / FFmpeg backend).
"""

def main() -> None:
    text = TARGET.read_text(encoding="utf-8")

    # already patched?
    if "Default is mp4v for Windows compatibility" in text:
        print("[skip] fourcc note already present")
        return

    # find the first occurrence of fourcc default
    pat = re.compile(r'(?m)^(?P<indent>\s*)fourcc:\s*str\s*=\s*"mp4v"\s*$')
    m = pat.search(text)
    if not m:
        raise SystemExit('could not find: fourcc: str = "mp4v"')

    indent = m.group("indent")
    note = NOTE_BLOCK.replace("    ", indent)

    # insert note block right before the fourcc line
    start = m.start()
    new_text = text[:start] + note + text[start:]

    TARGET.write_text(new_text, encoding="utf-8")
    print("[ok] inserted fourcc note")

if __name__ == "__main__":
    main()
