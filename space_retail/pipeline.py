"""Video to session: YOLO11 detection, colour-aware tracking, gestures."""
from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import pandas as pd

from . import actions as videomae
from . import reach
from .analytics import drop_short_tracks, locate, zone_visits
from .lang import tr
from .session import ACTION_COLUMNS, SESSIONS_DIR, SHELF, TRACK_COLUMNS, Session, Zone
from .stitch import stitch

YOLO_WEIGHTS = Path(__file__).resolve().parent.parent / "models" / "yolo11n.pt"
PERSON = 0
MIN_ACTION_STOP_S = 2.0  # shorter stops are not searched for gestures
REACH, VIDEOMAE = "reach", "videomae"  # ways to recognise gestures
ORANGE, GREEN = (48, 114, 244), (20, 150, 0)

Progress = Callable[[float, str], None]


@dataclass
class VideoInfo:
    fps: float
    frames: int
    width: int
    height: int

    @property
    def duration(self) -> float:
        return self.frames / self.fps


def probe(video: Path) -> VideoInfo:
    cap = cv2.VideoCapture(str(video))
    try:
        ok, frame = cap.read()
        if not ok:
            raise ValueError(tr("This video cannot be read: unsupported format or empty file.",
                                "Vidéo illisible : format non pris en charge ou fichier vide."))
        fps = cap.get(cv2.CAP_PROP_FPS)
        fps = fps if 1 <= fps <= 240 else 25.0
        frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        return VideoInfo(fps, frames, frame.shape[1], frame.shape[0])
    finally:
        cap.release()


def background(video: Path, samples: int = 25) -> np.ndarray:
    """Median of frames across the video: people who move disappear from it."""
    info = probe(video)
    cap = cv2.VideoCapture(str(video))
    frames = []
    try:
        for i in np.unique(np.linspace(0, info.frames - 1, samples).astype(int)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, frame = cap.read()
            if ok:
                frames.append(frame)
        if not frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            frames.append(cap.read()[1])
    finally:
        cap.release()
    return np.median(np.stack(frames), axis=0).astype(np.uint8)


def blur_head(image: np.ndarray, x1: float, y1: float, x2: float, y2: float) -> None:
    """Blur the upper part of a person box in place. No face detector to miss.

    A raised arm puts the face lower in the box and makes it wider for its height, so
    the strip grows with the width. A body cut off by the bottom of the image can leave
    only a head in the box: then the strip may cover all of it.
    """
    h, w = image.shape[:2]
    cut_off = y2 >= 0.98 * h
    strip = (min(max(0.4 * (y2 - y1), 1.5 * (x2 - x1)), y2 - y1) if cut_off
             else min(max(0.4 * (y2 - y1), x2 - x1), 0.65 * (y2 - y1)))
    a, b = int(max(0, x1)), int(min(w, x2))
    c, d = int(max(0, y1 - 0.1 * (y2 - y1))), int(min(h, y1 + strip))
    if b - a > 2 and d - c > 2:
        tiny = cv2.resize(image[c:d, a:b], (4, 4), interpolation=cv2.INTER_AREA)
        image[c:d, a:b] = cv2.resize(tiny, (b - a, d - c), interpolation=cv2.INTER_LINEAR)


def blur_boxes(tracks: pd.DataFrame, stride: int, around: int = 2) -> dict[int, list[tuple]]:
    """Boxes to blur per frame: each person's box joined with its neighbours in time.

    The tracker smooths boxes, so they trail behind a person who moves fast.
    """
    near = pd.concat([tracks.assign(frame=tracks.frame + k * stride)
                      for k in range(-around, around + 1)])
    joined = near.groupby(["frame", "track_id"]).agg(
        x1=("x1", "min"), y1=("y1", "min"), x2=("x2", "max"), y2=("y2", "max")).reset_index()
    return {f: list(g[["x1", "y1", "x2", "y2"]].itertuples(index=False, name=None))
            for f, g in joined.groupby("frame")}


def _draw(image: np.ndarray, people: list[tuple], zones: list[Zone],
          reaching: set[int] = frozenset(), blurred: list[tuple] = ()) -> np.ndarray:
    h, w = image.shape[:2]
    for box in blurred:
        blur_head(image, *box)
    overlay = image.copy()
    for z in zones:
        cv2.fillPoly(overlay, [z.pixels(w, h)], (224, 125, 37))
    image = cv2.addWeighted(overlay, 0.18, image, 0.82, 0)
    for z in zones:
        cv2.polylines(image, [z.pixels(w, h)], True, (224, 125, 37), 2, cv2.LINE_AA)
    for tid, x1, y1, x2, y2, _ in people:
        p = (int(x1), int(y1))
        color, label = (GREEN, f"#{tid} geste") if tid in reaching else (ORANGE, f"#{tid}")
        cv2.rectangle(image, p, (int(x2), int(y2)), color, 2)
        cv2.putText(image, label, (p[0] + 4, p[1] + 20), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, color, 2, cv2.LINE_AA)
    return image


def _writer(path: Path, width: int, height: int, fps: float):
    """H.264 writer (browsers cannot play OpenCV's default codec)."""
    import imageio_ffmpeg
    scale = min(1.0, 960 / width)
    size = (int(width * scale) // 2 * 2, int(height * scale) // 2 * 2)
    gen = imageio_ffmpeg.write_frames(str(path), size, pix_fmt_in="bgr24", fps=fps,
                                      codec="libx264", macro_block_size=2, quality=6)
    gen.send(None)
    return gen, size


def track_people(video: Path, info: VideoInfo, target_fps: float = 8,
                 max_seconds: float | None = None, imgsz: int = 960,
                 progress: Progress = lambda *_: None) -> tuple[pd.DataFrame, float, float]:
    """Return tracks, seconds between analysed frames, and analysed duration."""
    from ultralytics import YOLO, settings
    from .tracking import MIN_CONFIDENCE, ColourTracker
    settings.update({"sync": False})  # no usage statistics sent out
    YOLO_WEIGHTS.parent.mkdir(exist_ok=True)
    model, tracker = YOLO(str(YOLO_WEIGHTS)), ColourTracker()
    stride = max(1, round(info.fps / target_fps))
    dt = stride / info.fps
    limit = min(info.frames, int(max_seconds * info.fps)) if max_seconds else info.frames
    rows, read = [], 0
    cap = cv2.VideoCapture(str(video))
    try:
        while (max_seconds is None or read < limit) and cap.grab():
            f, read = read, read + 1
            if f % stride:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                continue
            boxes = model.predict(frame, conf=MIN_CONFIDENCE, classes=[PERSON], imgsz=imgsz,
                                  verbose=False)[0].boxes
            rows += [(f, f / info.fps, *p)
                     for p in tracker.track(frame, boxes.data.cpu().numpy())]
            progress(min(1.0, read / limit), tr("Finding and following people",
                                                "Détection et suivi des clients"))
    finally:
        cap.release()
    tracks = pd.DataFrame(rows, columns=TRACK_COLUMNS)
    return stitch(tracks, tracker.appearance) if len(tracks) else tracks, dt, read / info.fps


def render(video: Path, info: VideoInfo, tracks: pd.DataFrame, actions: pd.DataFrame,
           zones: list[Zone], out_video: Path, dt: float, duration: float) -> None:
    """Annotated copy, made after tracking so numbers match the dashboard."""
    stride, end = round(dt * info.fps), round(duration * info.fps)
    people = {f: list(g[["track_id", "x1", "y1", "x2", "y2", "conf"]].itertuples(index=False,
                                                                                 name=None))
              for f, g in tracks.groupby("frame")}
    blurred = blur_boxes(tracks, stride)
    writer, size = _writer(out_video, info.width, info.height, 1 / dt)
    cap = cv2.VideoCapture(str(video))
    try:
        for f in range(end):
            if not cap.grab():
                break
            if f % stride:
                continue
            ok, frame = cap.retrieve()
            if ok:
                now = actions[(actions.t_start <= f / info.fps) & (actions.t_end > f / info.fps)]
                drawn = _draw(frame, people.get(f, []), zones, set(now.track_id),
                              blurred.get(f, []))
                writer.send(cv2.resize(drawn, size, interpolation=cv2.INTER_AREA).tobytes())
    finally:
        cap.release()
        writer.close()


def find_actions(video: Path, info: VideoInfo, tracks: pd.DataFrame, zones: list[Zone],
                 dt: float, method: str, recogniser, progress: Progress) -> pd.DataFrame:
    shelves = {z.id for z in zones if z.kind == SHELF}
    located = locate(drop_short_tracks(tracks), zones, info.width, info.height)
    visits = zone_visits(located, dt)
    stops = visits[(visits.dwell >= MIN_ACTION_STOP_S) & visits.zone_id.isin(shelves)]
    if stops.empty:
        return pd.DataFrame(columns=ACTION_COLUMNS)
    doing = tr("Looking for gestures", "Recherche des gestes")
    progress(0, doing)
    report = lambda p: progress(p, doing)
    if method == REACH:
        return reach.recognise(video, located, stops, dt, recogniser or reach.PoseReader(), report)
    return videomae.recognise(video, tracks, stops, info.fps, info.width, info.height,
                              recogniser or videomae.ActionRecogniser(), report)


def analyse(video: Path, zones: list[Zone], name: str, *, method: str | None = REACH,
            target_fps: float = 8, max_seconds: float | None = None, imgsz: int = 960,
            recogniser=None, sessions_dir: Path = SESSIONS_DIR,
            progress: Progress = lambda *_: None) -> Session:
    """Run the whole pipeline and save the session. `method`: REACH, VIDEOMAE or None."""
    if method not in (REACH, VIDEOMAE, None):
        raise ValueError(f"Unknown method: {method}")
    info = probe(video)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20] or "video"
    path = sessions_dir / f"{time.strftime('%m%d-%H%M%S')}-{slug}"
    path.mkdir(parents=True)
    started = time.perf_counter()
    try:
        share = 0.45 if method else 0.9
        tracks, dt, duration = track_people(video, info, target_fps, max_seconds, imgsz,
                                            lambda p, m: progress(p * share, m))
        actions = pd.DataFrame(columns=ACTION_COLUMNS)
        if method:
            actions = find_actions(video, info, tracks, zones, dt, method, recogniser,
                                   lambda p, m: progress(share + p * (0.9 - share), m))
        progress(0.9, tr("Making the annotated video", "Création de la vidéo annotée"))
        render(video, info, tracks, actions, zones, path / "annotated.mp4", dt, duration)
        session = Session(
            name=name, width=info.width, height=info.height, duration=duration, sample_dt=dt,
            zones=zones, tracks=tracks, actions=actions, background=background(video),
            actions_analysed=method is not None,
            extra={"method": method, "imgsz": imgsz,
                   "processing_s": round(time.perf_counter() - started, 1)})
        session.save(path)
    except BaseException:
        shutil.rmtree(path, ignore_errors=True)
        raise
    progress(1.0, tr("Done", "Terminé"))
    return session
