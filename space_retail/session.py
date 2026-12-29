"""An analysed video on disk: metadata, zones, tracks and actions.

The pipeline and the simulator both write this format and the dashboard only
reads it, so neither model is needed to explore results.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SESSIONS_DIR = DATA_DIR / "sessions"

TRACK_COLUMNS = ["frame", "t", "track_id", "x1", "y1", "x2", "y2", "conf"]
ACTION_COLUMNS = ["track_id", "t_start", "t_end", "zone_id", "action", "score"]

SHELF, ENTRANCE, CHECKOUT, STAFF = "shelf", "entrance", "checkout", "staff"


@dataclass
class Zone:
    id: str
    name: str
    kind: str  # SHELF, ENTRANCE, CHECKOUT or STAFF
    polygon: list[list[float]]  # normalised [x, y] pairs, 0..1

    def pixels(self, width: int, height: int) -> np.ndarray:
        return np.rint(np.array(self.polygon) * [width, height]).astype(np.int32)


@dataclass
class Session:
    name: str
    width: int
    height: int
    duration: float
    sample_dt: float  # seconds between two analysed frames
    zones: list[Zone]
    tracks: pd.DataFrame
    actions: pd.DataFrame
    background: np.ndarray  # BGR
    simulated: bool = False
    actions_analysed: bool = False
    # Whether actions are accurate enough to feed the funnel and recommendations.
    actions_trusted: bool = False
    extra: dict = field(default_factory=dict)
    path: Path | None = None

    @property
    def video(self) -> Path | None:
        p = self.path / "annotated.mp4" if self.path else None
        return p if p and p.exists() else None

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.tracks.to_csv(path / "tracks.csv", index=False, float_format="%.3f")
        self.actions.to_csv(path / "actions.csv", index=False, float_format="%.3f")
        if not cv2.imwrite(str(path / "background.jpg"), self.background):
            raise OSError(f"Cannot write {path / 'background.jpg'}")
        meta = {
            "name": self.name, "width": self.width, "height": self.height,
            "duration": self.duration, "sample_dt": self.sample_dt,
            "simulated": self.simulated, "actions_analysed": self.actions_analysed,
            "actions_trusted": self.actions_trusted,
            "extra": self.extra, "zones": [asdict(z) for z in self.zones],
        }
        # Written last: a folder without meta.json is an unfinished analysis.
        (path / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        self.path = path

    @classmethod
    def load(cls, path: Path) -> "Session":
        meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
        zones = [Zone(**z) for z in meta.pop("zones")]
        return cls(**meta, zones=zones, path=path,
                   tracks=pd.read_csv(path / "tracks.csv"),
                   actions=pd.read_csv(path / "actions.csv", dtype={"zone_id": str}),
                   background=cv2.imread(str(path / "background.jpg")))


def list_sessions() -> dict[str, Path]:
    """Finished sessions as {folder id: path}, newest first."""
    found = [p.parent for p in SESSIONS_DIR.glob("*/meta.json")]
    found.sort(key=lambda p: (p / "meta.json").stat().st_mtime, reverse=True)
    return {p.name: p for p in found}
