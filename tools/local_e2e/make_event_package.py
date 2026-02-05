from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def make_event_package(meta_in: Dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = dict(meta_in)
    meta["bbox"] = meta_in.get("bbox")
    meta["edge_score"] = meta_in.get("edge_score")
    meta["complete"] = bool(meta_in.get("complete", False))

    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
