from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class QueuePaths:
    root: Path

    @property
    def incoming(self) -> Path:
        return self.root / "incoming"

    @property
    def pending(self) -> Path:
        return self.root / "pending"

    @property
    def processing(self) -> Path:
        return self.root / "processing"

    @property
    def done(self) -> Path:
        return self.root / "done"

    @property
    def failed(self) -> Path:
        return self.root / "failed"

    def ensure(self) -> None:
        for p in [self.incoming, self.pending, self.processing, self.done, self.failed]:
            p.mkdir(parents=True, exist_ok=True)


def default_queue_paths() -> QueuePaths:
    return QueuePaths(root=Path("outputs") / "queue")
