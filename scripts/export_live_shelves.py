"""Shelf masks and the floor zones Python draws from them, for web/src/live/shelves.test.ts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from space_retail import shelves  # noqa: E402

CLIPS = {"supermarket": "nvidia-scene071-cam0645/video.mp4", "tableware": "store-aisle-detection.mp4"}


def runs(mask: np.ndarray) -> list[int]:
    """Lengths of alternating 0 and 1 runs, starting with 0."""
    flat = np.concatenate([[0], mask.ravel().astype(int), [2]])
    edges = np.flatnonzero(np.diff(flat))
    return np.diff(np.concatenate([[0], edges])).tolist()


if __name__ == "__main__":
    model, out = shelves.load_model(), {}
    print("model image size:", model.overrides.get("imgsz"))
    for clip, source in CLIPS.items():
        masks = shelves.find_shelves(shelves.sample_frames(ROOT / "data" / "samples" / source), model)
        out[clip] = {"height": masks[0].shape[0], "masks": [runs(m) for m in masks],
                     "outlines": [shelves.outline(m) for m in masks],
                     "floors": {str(r): shelves.floor_in_front(masks, r) for r in (0.1, 0.22, 0.32)}}
        print(clip, len(masks), "shelves")
    path = ROOT / "web" / "src" / "live" / "reference" / "shelves.json"
    path.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
