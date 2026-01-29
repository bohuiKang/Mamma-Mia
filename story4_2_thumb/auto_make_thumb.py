from pathlib import Path
import json
import logging

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("auto_thumb")

def try_make_thumb_and_patch_meta(event_dir: str):
    try:
        from story4_2_thumb.thumb import make_thumb
    except Exception as e:
        log.warning("thumb import failed: %s", e)
        return

    event_dir_p = Path(event_dir)
    meta_fp = event_dir_p / "meta.json"
    thumb_fp = event_dir_p / "thumb.jpg"

    try:
        # 1) thumb 생성
        make_thumb(str(event_dir_p))

        # 2) 생성 확인
        if not thumb_fp.exists():
            log.warning("thumb not created: %s", thumb_fp)
            return

        # 3) meta.json patch
        if meta_fp.exists():
            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
            meta["image_ref"] = str(thumb_fp)
            meta_fp.write_text(
                json.dumps(meta, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            log.info("thumb created & image_ref patched")
        else:
            log.warning("meta.json missing: %s", meta_fp)

    except Exception as e:
        log.warning("thumb make/patch failed: %s", e)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--event_dir", required=True)
    args = ap.parse_args()
    try_make_thumb_and_patch_meta(args.event_dir)
