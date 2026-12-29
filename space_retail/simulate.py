"""Simulated store, so the dashboard can be shown without any footage.

Behaviour is invented. Nothing here comes from a real shop.
"""
from __future__ import annotations

import cv2
import numpy as np
import pandas as pd

from .analytics import INSPECT, RETURN, TAKE
from .lang import tr
from .session import (ACTION_COLUMNS, CHECKOUT, ENTRANCE, SHELF, TRACK_COLUMNS,
                      Session, Zone)

W, H, DT = 1280, 720, 0.25
CORRIDOR_Y = 370

# id, (English, French), floor area in front of the shelf, appeal, stop chance, stop seconds, interaction chance
SHELVES = [
    ("fruits", ("Fruit and vegetables", "Fruits et légumes"), (120, 190, 440, 320), 0.80, 0.80, 22, 0.80),
    ("bakery", ("Bakery", "Boulangerie"), (480, 190, 800, 320), 0.62, 0.75, 13, 0.85),
    ("drinks", ("Drinks", "Boissons"), (840, 190, 1110, 320), 0.55, 0.62, 14, 0.70),
    ("grocery", ("Groceries", "Épicerie"), (120, 420, 440, 550), 0.68, 0.30, 11, 0.60),
    ("frozen", ("Frozen food", "Surgelés"), (480, 420, 800, 550), 0.42, 0.65, 27, 0.32),
    ("hygiene", ("Toiletries", "Hygiène"), (840, 420, 1110, 550), 0.17, 0.60, 15, 0.55),
]
# The same store after two invented changes, to show the comparison: a sign towards the
# toiletries (more people go there) and an end-of-aisle display for the groceries (more stop).
CHANGED = {"hygiene": {3: 0.50}, "grocery": {4: 0.62}}


def _rect(x1, y1, x2, y2):
    return [[x / W, y / H] for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2))]


def _background() -> np.ndarray:
    img = np.full((H, W, 3), (244, 243, 241), np.uint8)
    for x in range(0, W, 80):
        cv2.line(img, (x, 0), (x, H), (234, 233, 231), 1)
    for y in range(0, H, 80):
        cv2.line(img, (0, y), (W, y), (234, 233, 231), 1)
    for _, _, (x1, y1, x2, y2), *_ in SHELVES:
        top, bottom = (y1 - 70, y1 - 8) if y1 < CORRIDOR_Y else (y2 + 8, y2 + 70)
        cv2.rectangle(img, (x1, top), (x2, bottom), (206, 203, 199), -1)
        for x in range(x1 + 32, x2, 32):
            cv2.line(img, (x, top), (x, bottom), (186, 183, 179), 1)
    cv2.rectangle(img, (1195, 230), (1225, 510), (206, 203, 199), -1)
    return img


def simulate_store(shoppers: int = 90, minutes: float = 40, seed: int = 7,
                   changed: bool = False) -> Session:
    shelves = [tuple(CHANGED.get(s[0], {}).get(i, v) for i, v in enumerate(s)) if changed else s
               for s in SHELVES]
    rng = np.random.default_rng(seed)
    duration = minutes * 60
    zones = [Zone(i, tr(*n), SHELF, _rect(*box)) for i, n, box, *_ in SHELVES]
    zones.append(Zone("entrance", tr("Entrance", "Entrée"), ENTRANCE, _rect(0, 290, 90, 450)))
    zones.append(Zone("checkout", tr("Checkout", "Caisse"), CHECKOUT, _rect(1125, 230, 1190, 510)))

    # Arrivals bunch up around two thirds of the way through.
    rush = rng.normal(0.62, 0.12, shoppers // 2)
    flat = rng.uniform(0, 0.93, shoppers - shoppers // 2)
    arrivals = np.sort(np.clip(np.concatenate([rush, flat]), 0, 0.95)) * duration

    tracks, actions = [], []
    for track_id, start in enumerate(arrivals, start=1):
        points = [(5.0, rng.uniform(320, 420))]  # one position every DT
        speed = rng.uniform(75, 120)  # pixels per second

        def walk(x, y):
            x0, y0 = points[-1]
            n = max(1, int(np.hypot(x - x0, y - y0) / speed / DT))
            points.extend((x0 + (x - x0) * k / n, y0 + (y - y0) * k / n)
                          for k in range(1, n + 1))

        chosen = [s for s in shelves if rng.random() < s[3]]
        chosen.sort(key=lambda s: s[2][0] + rng.normal(0, 130))
        interacted = False
        for zid, _, (x1, y1, x2, y2), _, p_stop, seconds, p_act in chosen:
            x = rng.uniform(x1 + 30, x2 - 30)
            near_shelf = y1 + 25 if y1 < CORRIDOR_Y else y2 - 15
            lane = CORRIDOR_Y + rng.uniform(-30, 30)
            walk(x, lane)
            if rng.random() >= p_stop:  # crosses the area without stopping
                walk(x, (y1 + y2) / 2)
                walk(x, lane)
                continue
            walk(x, near_shelf + rng.uniform(-8, 8))
            stay = float(np.clip(rng.lognormal(np.log(seconds), 0.5), 3.5, 120))
            t0, (px, py) = start + len(points) * DT, points[-1]
            drift = np.cumsum(rng.normal(0, 0.8, (int(stay / DT), 2)), axis=0).clip(-15, 15)
            points.extend((px + dx, py + dy) for dx, dy in drift)
            if rng.random() < p_act:
                interacted = True
                kinds = [INSPECT] if rng.random() < 0.6 else []
                if not kinds or rng.random() < 0.75:
                    kinds.append(TAKE)
                    if rng.random() < (0.45 if zid == "drinks" else 0.12):
                        kinds.append(RETURN)
                step = stay / (len(kinds) + 1)
                for k, kind in enumerate(kinds, start=1):
                    actions.append((track_id, t0 + k * step, t0 + k * step + 1.5, zid,
                                    kind, rng.uniform(0.55, 0.95)))
            walk(x, lane)
        if interacted and rng.random() < 0.85:
            walk(1158, rng.uniform(280, 470))
            points.extend([points[-1]] * int(rng.uniform(20, 70) / DT))
            walk(1158, 640)
            walk(1275, 660)
        else:
            walk(5, rng.uniform(320, 420))

        for k, (x, y) in enumerate(points):
            t = start + k * DT
            if t >= duration:
                break
            tracks.append((round(t / DT), t, track_id, x - 17, y - 88, x + 17, y, 0.9))

    acts = pd.DataFrame(actions, columns=ACTION_COLUMNS)
    return Session(
        name=tr("Simulated store, after a change", "Magasin simulé, après un changement")
        if changed else tr("Simulated store", "Magasin simulé"), width=W, height=H, duration=duration, sample_dt=DT,
        zones=zones, tracks=pd.DataFrame(tracks, columns=TRACK_COLUMNS),
        actions=acts[acts.t_end < duration].reset_index(drop=True),
        background=_background(), simulated=True, actions_analysed=True, actions_trusted=True)
