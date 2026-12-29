"""Reference results that the browser version of the tracker must reproduce.

    python scripts/export_live_test.py [folder] [seconds]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from space_retail import stitch as st  # noqa: E402
from space_retail.analytics import drop_short_tracks  # noqa: E402
from space_retail.pipeline import YOLO_WEIGHTS, probe  # noqa: E402
from space_retail.tracking import MIN_CONFIDENCE, ColourTracker  # noqa: E402

CLIPS = {"supermarket": ("nvidia-scene071-cam0645/video.mp4", 60), "tableware": ("store-aisle-detection.mp4", 20)}


def main(folder: Path, seconds: float) -> None:
    from ultralytics import YOLO
    model, real_look = YOLO(str(YOLO_WEIGHTS)), st.Appearance.look
    for clip, (source, start) in CLIPS.items():
        source = ROOT / "data" / "samples" / source
        info = probe(source)
        stride, frames, rows = max(1, round(info.fps / 8)), [], []
        dt = stride / info.fps

        def look(image, boxes):  # rounded, so that both versions read the same numbers
            colours, hidden = real_look(image, boxes)
            return np.round(colours, 3), hidden
        st.Appearance.look = staticmethod(look)
        tracker = ColourTracker()
        cap = cv2.VideoCapture(str(source))
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(start * info.fps))
        for f in range(int(min(seconds, info.duration - start) * info.fps)):
            if not cap.grab():
                break
            if f % stride:
                continue
            image = cap.retrieve()[1]
            boxes = model.predict(image, conf=MIN_CONFIDENCE, classes=[0], imgsz=960, verbose=False)[0].boxes
            data = np.round(boxes.data.cpu().numpy(), 2)
            k = f // stride
            rows += [(k, k * dt, *p) for p in tracker.track(image, data)]
            frames.append([{"b": [round(float(v), 2) for v in d[:5]], "h": int(h),
                            "c": {int(i): round(float(c[i]), 3) for i in np.flatnonzero(c)}}
                           for d, c, h in zip(data, tracker.colours, tracker.hidden)])
        tracks = pd.DataFrame(rows, columns=["frame", "t", "track_id", "x1", "y1", "x2", "y2", "conf"])
        joined = st.stitch(tracks, tracker.appearance)
        final = drop_short_tracks(joined)
        flat = lambda d: [[int(r.frame), int(r.track_id), *(round(float(v), 1) for v in (r.x1, r.y1, r.x2, r.y2))]
                          for r in d.itertuples()]
        out = folder / f"{clip}.tracks.json"
        out.write_text(json.dumps({"dt": dt, "frames": frames, "tracked": flat(tracks), "final": flat(final)},
                                  separators=(",", ":")), encoding="utf-8")
        print(clip, len(frames), "frames", tracks.track_id.nunique(), "->", final.track_id.nunique(), "people",
              out.stat().st_size // 1000, "kB")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "web" / "src" / "live" / "reference",
         float(sys.argv[2]) if len(sys.argv) > 2 else 12)
