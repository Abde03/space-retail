"""Suggest one floor zone per shelf, for the user to accept, correct or refuse.

A segmentation model outlines the shelves. A zone must cover the floor where customers
stand, so each outline is turned into a band around the foot of its shelf.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np

from .lang import tr

WEIGHTS = Path(__file__).resolve().parent.parent / "models" / "shelf-seg.pt"
SOURCE = "https://huggingface.co/cheesecz/shelf-segmentation"
# A .pt file can run code when it is loaded. This exact file was checked: it only
# refers to PyTorch and Ultralytics layers.
SHA256 = "9b14bb69a823bfd0bda2f9e2da1d78ad2568ea69a50592c21c4594636f7cdcf4"
MIN_CONFIDENCE = 0.5
MAX_OVERLAP = 0.5   # share of a shelf already covered by a surer one
REACH_OUT = 0.22    # depth of the band in front of the shelf, in image widths, at the bottom
REACH_IN = 0.08     # part of the band on the shelf itself: displays often hide the feet
WORK_WIDTH = 480


def available() -> bool:
    return WEIGHTS.exists()


def load_model():
    if hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() != SHA256:
        raise ValueError(tr(f"{WEIGHTS.name} is not the verified file. Source: {SOURCE}",
                            f"{WEIGHTS.name} n'est pas le fichier vérifié. Source : {SOURCE}"))
    from ultralytics import YOLO
    return YOLO(str(WEIGHTS), task="segment")


def sample_frames(video: Path, count: int = 3) -> list[np.ndarray]:
    """Sharp frames spread over the video: the averaged background blurs if the camera moves."""
    cap = cv2.VideoCapture(str(video))
    total, frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), []
    for i in range(count):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * i / count))
        ok, frame = cap.read()
        if ok:
            frames.append(frame)
    cap.release()
    return frames


def distinct(masks: list[np.ndarray]) -> list[np.ndarray]:
    """Drop shelves mostly covered by a surer one. `masks`: surest first."""
    kept: list[np.ndarray] = []
    for m in masks:
        if m.any() and all((m & k).sum() <= MAX_OVERLAP * m.sum() for k in kept):
            kept.append(m)
    return kept


def find_shelves(frames: list[np.ndarray], model=None) -> list[np.ndarray]:
    """Shelf masks, WORK_WIDTH wide, from the frame that shows the most shelf area."""
    model = model or load_model()
    best: list[np.ndarray] = []
    for frame in frames:
        size = WORK_WIDTH, round(WORK_WIDTH * frame.shape[0] / frame.shape[1])
        r = model.predict(frame, conf=MIN_CONFIDENCE, retina_masks=True, verbose=False)[0]
        if r.masks is None:
            continue
        order = r.boxes.conf.argsort(descending=True).tolist()
        masks = r.masks.data.cpu().numpy().astype(np.uint8)
        found = distinct([cv2.resize(masks[i], size) > 0 for i in order])
        if sum(m.sum() for m in found) > sum(m.sum() for m in best):
            best = found
    return best


def _depth_inside(m: np.ndarray) -> np.ndarray:
    """Distance from each shelf pixel to the shelf's outline.

    A shelf cut off by the left or right side of the image has no outline there, even when
    its mask stops a few pixels short. The bottom does count: that is where the feet of
    close customers are cut off.
    """
    gap = m.shape[1] // 40
    wide = cv2.copyMakeBorder(m[:, gap:-gap].astype(np.uint8), 0, 0, gap, gap,
                              cv2.BORDER_REPLICATE)
    wide = cv2.copyMakeBorder(wide, 0, 1, 0, 0, cv2.BORDER_CONSTANT)
    return cv2.distanceTransform(wide, cv2.DIST_L2, 5)[:-1]


def _polygon(band: np.ndarray) -> np.ndarray | None:
    """Simplified outline of the largest patch, in pixels."""
    h, w = band.shape
    contours, _ = cv2.findContours(band.astype(np.uint8), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea)
    c = cv2.approxPolyDP(c, 0.006 * (w + h), True)[:, 0]
    return c if len(c) >= 3 and cv2.contourArea(c) >= 0.005 * w * h else None


def _normalised(polygon: np.ndarray, m: np.ndarray) -> list[list[float]]:
    return (polygon / [m.shape[1] - 1, m.shape[0] - 1]).round(4).tolist()


def outline(shelf: np.ndarray) -> list[list[float]]:
    """The shelf itself, to show the user what was found. Empty if it is tiny."""
    c = _polygon(shelf)
    return [] if c is None else _normalised(c, shelf)


def floor_in_front(shelves: list[np.ndarray], reach_out: float = REACH_OUT
                   ) -> list[list[list[float]] | None]:
    """For each shelf, the floor at its foot, nearest shelf first served. None if too small."""
    if not shelves:
        return []
    h, w = shelves[0].shape
    rows = np.arange(h)[:, None]
    depth = w * (rows + 1) / h  # the same distance looks longer near the camera
    outside = np.stack([cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5)
                        for m in shelves])
    nearest = outside.argmin(0)
    any_shelf = np.any(shelves, axis=0)
    # One floor for all shelves: none of it is visible above the farthest shelf foot
    # (the foot is the lowest shelf row in a column).
    horizon = min((h - 1 - m[::-1].argmax(0))[m.any(0)].min() for m in shelves)
    out = []
    for i, m in enumerate(shelves):
        floor = (~any_shelf & (nearest == i) & (outside[i] <= reach_out * depth)
                 & (rows >= horizon))
        edge = (m & (_depth_inside(m) <= REACH_IN * depth)
                & (rows >= horizon - REACH_IN * depth))
        band = (floor | edge).astype(np.uint8)
        band = cv2.morphologyEx(band, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        c = _polygon(band)
        out.append(None if c is None else _normalised(c, band))
    return out


def find_sections(video: Path, model=None) -> list[np.ndarray]:
    """Shelf masks that have floor in front of them, left to right."""
    found = find_shelves(sample_frames(video), model)
    usable = [m for m, floor in zip(found, floor_in_front(found)) if floor]
    return sorted(usable, key=lambda m: np.nonzero(m)[1].mean())
