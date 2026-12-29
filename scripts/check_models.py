"""Run the real models on a clip made by panning over Ultralytics' sample photo.

Checks that detection, tracking, actions and saving work together. It says
nothing about accuracy in a shop.
"""
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import ultralytics

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from space_retail import pipeline
from space_retail.analytics import Analysis
from space_retail.session import SHELF, Session, Zone

SECONDS, FPS, W, H = 8, 16, 700, 1000


def make_clip(path: Path) -> None:
    photo = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    gen, _ = pipeline._writer(path, W, H, FPS)
    for f in range(SECONDS * FPS):
        x = int((photo.shape[1] - W) * (0.5 + 0.5 * np.sin(f / FPS)))
        y = photo.shape[0] - H
        gen.send(photo[y:y + H, x:x + W].tobytes())
    gen.close()


if __name__ == "__main__":
    method = next((m for m in ("reach", "videomae") if f"--{m}" in sys.argv), "reach")
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "clip.mp4"
        make_clip(clip)
        zones = [Zone("z1", "Gauche", SHELF, [[0, .5], [.5, .5], [.5, 1], [0, 1]]),
                 Zone("z2", "Droite", SHELF, [[.51, .5], [1, .5], [1, 1], [.51, 1]])]
        t = time.perf_counter()
        s = pipeline.analyse(clip, zones, "check", method=method,
                             sessions_dir=Path(tmp) / "s")
        a = Analysis(Session.load(s.path))
        print(f"video {s.duration:.1f}s, processed in {time.perf_counter() - t:.1f}s")
        print("tracks", a.n_tracks, "| rows per track",
              s.tracks.track_id.value_counts().to_dict())
        print(a.zone_stats[["name", "visitors", "stoppers", "median_stop", "interacting"]])
        print("actions\n", s.actions)
        print("annotated video bytes", s.video.stat().st_size)
        if len(sys.argv) > 1 and not sys.argv[-1].startswith("--"):
            cap = cv2.VideoCapture(str(s.video))
            cap.set(cv2.CAP_PROP_POS_FRAMES, 20)
            cv2.imwrite(sys.argv[-1], cap.read()[1])
            cap.release()
