"""Recognise shelf interactions with VideoMAE (Something-Something V2).

EXPERIMENTAL. The model learned from close-up clips of hands and objects, not
from ceiling cameras. Fine-tune it on store footage before trusting it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import pandas as pd

from .analytics import INSPECT, RETURN, TAKE
from .session import ACTION_COLUMNS

MODEL_ID = "MCG-NJU/videomae-base-finetuned-ssv2"
CLIP_FRAMES = 16
CLIP_SECONDS = 2.5
MAX_CLIPS_PER_STOP = 3

# Beginnings of the SSv2 class names that correspond to each retail action.
# The model writes them with brackets ("Picking [something] up"), removed below.
LABEL_PREFIXES = {
    TAKE: ("Picking something up", "Taking ", "Pulling something out of",
           "Lifting something up completely without", "Removing something"),
    RETURN: ("Putting ", "Stuffing "),
    INSPECT: ("Holding ", "Showing something to the camera", "Turning something upside down"),
}


def group_labels(id2label: dict[int, str]) -> dict[str, list[int]]:
    """Map each retail action to the model's class indices."""
    names = {int(i): name.replace("[", "").replace("]", "") for i, name in id2label.items()}
    groups = {action: [i for i, name in names.items() if name.startswith(prefixes)]
              for action, prefixes in LABEL_PREFIXES.items()}
    missing = [action for action, ids in groups.items() if not ids]
    if missing:  # otherwise the app would quietly report no action at all
        raise ValueError(f"No model class matches: {', '.join(missing)}")
    return groups


class ActionRecogniser:
    def __init__(self, threshold: float = 0.35):
        import torch
        from transformers import VideoMAEForVideoClassification, VideoMAEImageProcessor
        self.torch = torch
        self.threshold = threshold
        self.processor = VideoMAEImageProcessor.from_pretrained(MODEL_ID)
        self.model = VideoMAEForVideoClassification.from_pretrained(MODEL_ID).eval()
        self.groups = group_labels(self.model.config.id2label)

    def scores(self, clip: list[np.ndarray]) -> dict[str, float]:
        """Total probability of each retail action for 16 RGB frames."""
        inputs = self.processor(list(clip), return_tensors="pt")
        with self.torch.inference_mode():
            probs = self.model(**inputs).logits.softmax(-1)[0].numpy()
        return {a: float(probs[ids].sum()) for a, ids in self.groups.items()}

    def __call__(self, clip: list[np.ndarray]) -> tuple[str, float] | None:
        action, score = max(self.scores(clip).items(), key=lambda kv: kv[1])
        return (action, score) if score >= self.threshold else None


def clip_windows(stops: pd.DataFrame) -> list[tuple[int, str, float, float]]:
    """Spread at most MAX_CLIPS_PER_STOP clips evenly over each stop."""
    out = []
    for s in stops.itertuples():
        n = int(np.clip(s.dwell // CLIP_SECONDS, 1, MAX_CLIPS_PER_STOP))
        length = min(CLIP_SECONDS, s.dwell)
        for start in np.linspace(s.t_start, s.t_end - length, n):
            out.append((s.track_id, s.zone_id, float(start), float(start + length)))
    return out


def crop_box(boxes: pd.DataFrame, width: int, height: int) -> tuple[int, int, int, int]:
    """One square crop around the person for the whole clip, with room for arms."""
    x1, y1, x2, y2 = boxes.x1.min(), boxes.y1.min(), boxes.x2.max(), boxes.y2.max()
    half = max(x2 - x1, y2 - y1) * 0.6
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    return (int(max(0, cx - half)), int(max(0, cy - half)),
            int(min(width, cx + half)), int(min(height, cy + half)))


def recognise(video: Path, tracks: pd.DataFrame, stops: pd.DataFrame, fps: float,
              width: int, height: int, recogniser: Callable,
              progress: Callable[[float], None] = lambda _: None) -> pd.DataFrame:
    """Classify the clips of every stop in one sequential read of the video."""
    jobs, wanted = [], {}
    for track_id, zone_id, t0, t1 in clip_windows(stops):
        boxes = tracks[(tracks.track_id == track_id) & tracks.t.between(t0 - .3, t1 + .3)]
        if boxes.empty:
            continue
        frames = np.linspace(t0 * fps, max(t0 * fps, t1 * fps - 1), CLIP_FRAMES).astype(int)
        for f in set(frames.tolist()):
            wanted.setdefault(f, []).append(len(jobs))
        jobs.append(dict(track_id=track_id, zone_id=zone_id, t0=t0, t1=t1, frames=frames,
                         crop=crop_box(boxes, width, height), images={}))
    rows = []

    def finish(job):
        images, job["images"] = job["images"], None
        if not images:
            return
        # Frames missing at the very end of the file reuse the closest one read.
        clip = [images[min(images, key=lambda k: abs(k - f))] for f in job["frames"]]
        result = recogniser(clip)
        if result:
            rows.append((job["track_id"], job["t0"], job["t1"], job["zone_id"], *result))

    cap = cv2.VideoCapture(str(video))
    last = max(wanted, default=-1)
    try:
        for f in range(last + 1):
            if not cap.grab():
                break
            if f not in wanted:
                continue
            ok, image = cap.retrieve()
            if not ok:
                continue
            for j in wanted[f]:
                job = jobs[j]
                x1, y1, x2, y2 = job["crop"]
                crop = cv2.resize(image[y1:y2, x1:x2], (224, 224), interpolation=cv2.INTER_AREA)
                job["images"][f] = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
                if f == job["frames"][-1]:
                    finish(job)
            progress(f / max(last, 1))
    finally:
        cap.release()
    for job in jobs:
        if job["images"]:
            finish(job)
    return pd.DataFrame(rows, columns=ACTION_COLUMNS)
