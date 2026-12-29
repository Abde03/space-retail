"""Detect arms extended towards a shelf, and bending down to a low one, from body pose.

A reach says that a hand went towards a display. It does not say that a product
was taken, or which one. Hands hidden by the body or by someone else are missed. So is
an arm lowered while standing upright: it looks the same as an arm hanging at rest.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import pandas as pd

from .session import ACTION_COLUMNS

POSE_WEIGHTS = Path(__file__).resolve().parent.parent / "models" / "yolo11n-pose.pt"
REACH, REACH_LOW = "reach", "reach_low"
MIN_CONFIDENCE = 0.35  # of the shoulder and the wrist
MIN_EXTENSION = 0.6    # shoulder to wrist, in torso lengths
MIN_ANGLE = 40.0       # degrees away from an arm hanging straight down
MIN_LEAN = 30.0        # degrees of torso lean that count as bending down
MAX_HAND_ABOVE_HIP = 0.2  # torso lengths; a hand higher than this is not reaching low
MIN_HAND_BELOW_HIP = 0.5  # torso lengths; only bending puts a hand this low
MIN_DURATION_S = 0.5
MERGE_GAP_S = 1.0

ARMS = ((5, 9), (6, 10))  # COCO keypoints: (shoulder, wrist)
HIPS = (11, 12)


def arms(keypoints: np.ndarray, box_height: float) -> list[tuple[float, float, float]]:
    """(confidence, extension, angle) of each arm. keypoints: 17 rows of x, y, confidence."""
    shoulders = keypoints[[5, 6], :2].mean(0)
    torso = np.linalg.norm(keypoints[list(HIPS), :2].mean(0) - shoulders)
    torso = max(torso, 0.25 * box_height)  # bending forward shortens the torso on screen
    out = []
    for shoulder, wrist in ARMS:
        dx, dy = keypoints[wrist, :2] - keypoints[shoulder, :2]
        out.append((float(min(keypoints[shoulder, 2], keypoints[wrist, 2])),
                    float(np.hypot(dx, dy) / torso),
                    float(np.degrees(np.arctan2(abs(dx), dy)))))
    return out


def is_reaching(keypoints: np.ndarray, box_height: float) -> float:
    """Confidence that one arm is extended, or 0."""
    return max((c for c, ext, angle in arms(keypoints, box_height)
                if c >= MIN_CONFIDENCE and ext >= MIN_EXTENSION and angle >= MIN_ANGLE),
               default=0.0)


def is_reaching_low(keypoints: np.ndarray, box_height: float) -> float:
    """Confidence that the person bends down with a hand low, or 0.

    From the side, the torso leans and a hand at hip level is enough. Towards or away
    from the camera the torso does not lean on screen but looks shorter, so the hand
    ends up far below the hips when measured in torso lengths.
    """
    if keypoints[list(HIPS), 2].min() < MIN_CONFIDENCE:
        return 0.0
    shoulders, hips = keypoints[[5, 6], :2].mean(0), keypoints[list(HIPS), :2].mean(0)
    dx, dy = hips - shoulders
    leaning = np.degrees(np.arctan2(abs(dx), dy)) >= MIN_LEAN
    lowest = -MAX_HAND_ABOVE_HIP if leaning else MIN_HAND_BELOW_HIP
    torso = max(np.hypot(dx, dy), 0.25 * box_height)
    return max((c for (c, ext, _), (_, wrist) in zip(arms(keypoints, box_height), ARMS)
                if c >= MIN_CONFIDENCE and ext >= MIN_EXTENSION
                and keypoints[wrist, 1] - hips[1] >= lowest * torso),
               default=0.0)


def best_overlap(box: np.ndarray, others: np.ndarray, min_iou: float = 0.4) -> int | None:
    """Index of the box in `others` that overlaps `box` most."""
    if not len(others):
        return None
    size = (np.minimum(box[2:], others[:, 2:]) - np.maximum(box[:2], others[:, :2])).clip(0)
    inter = size.prod(1)
    iou = inter / ((box[2:] - box[:2]).prod() + (others[:, 2:] - others[:, :2]).prod(1) - inter)
    k = int(iou.argmax())
    return k if iou[k] >= min_iou else None


class PoseReader:
    def __init__(self):
        from ultralytics import YOLO, settings
        settings.update({"sync": False})  # no usage statistics sent out
        self.model = YOLO(str(POSE_WEIGHTS))

    def __call__(self, image: np.ndarray, box: np.ndarray) -> np.ndarray | None:
        """17 keypoints of the person in `box`, or None."""
        h, w = image.shape[:2]
        x1, y1, x2, y2 = box
        tall = y2 - y1
        # Tracking boxes often cut off a raised arm, so look around them too.
        left, top = int(max(0, x1 - .3 * tall)), int(max(0, y1 - .35 * tall))
        right, bottom = int(min(w, x2 + .3 * tall)), int(min(h, y2 + .05 * tall))
        crop = image[top:bottom, left:right]
        if crop.size == 0:
            return None
        found = self.model.predict(crop, imgsz=384, conf=0.2, verbose=False)[0]
        k = best_overlap(box - [left, top, left, top], found.boxes.xyxy.numpy())
        return None if k is None else found.keypoints.data.numpy()[k]


def events(samples: pd.DataFrame, sample_dt: float) -> pd.DataFrame:
    """Group reaching samples (track_id, t, zone_id, score, low) into actions."""
    rows = []
    s = samples[(samples.score > 0) & samples.zone_id.notna()].sort_values(["track_id", "t"])
    for (tid, zone), g in s.groupby(["track_id", "zone_id"]):
        for _, e in g.groupby((g.t.diff() > MERGE_GAP_S).cumsum()):
            # Count reaching samples, so two stray frames do not become a long gesture.
            if len(e) * sample_dt >= MIN_DURATION_S:
                kind = REACH_LOW if e.low.mean() > 0.5 else REACH
                rows.append((tid, e.t.min(), e.t.max() + sample_dt, zone, kind, e.score.mean()))
    return pd.DataFrame(rows, columns=ACTION_COLUMNS).sort_values("t_start", ignore_index=True)


def recognise(video: Path, located: pd.DataFrame, stops: pd.DataFrame, sample_dt: float,
              reader: Callable, progress: Callable[[float], None] = lambda _: None
              ) -> pd.DataFrame:
    """Find reaches during the given stops in one sequential read of the video."""
    pairs = located.merge(stops[["track_id", "zone_id", "t_start", "t_end"]],
                          on=["track_id", "zone_id"])
    pairs = pairs[(pairs.t >= pairs.t_start) & (pairs.t < pairs.t_end)]
    by_frame = dict(list(pairs.groupby("frame")))
    last = max(by_frame, default=-1)
    rows = []
    cap = cv2.VideoCapture(str(video))
    try:
        for f in range(last + 1):
            if not cap.grab():
                break
            if f not in by_frame:
                continue
            ok, image = cap.retrieve()
            if not ok:
                continue
            for p in by_frame[f].itertuples():
                pose = reader(image, np.array([p.x1, p.y1, p.x2, p.y2]))
                up = low = 0.0
                if pose is not None:
                    up, low = (check(pose, p.y2 - p.y1) for check in (is_reaching, is_reaching_low))
                # An arm clearly held out wins: leaning while reaching up is not a low reach.
                rows.append((p.track_id, p.t, p.zone_id, up or low, low > 0 and up == 0))
            progress(f / max(last, 1))
    finally:
        cap.release()
    return events(pd.DataFrame(rows, columns=["track_id", "t", "zone_id", "score", "low"]), sample_dt)
