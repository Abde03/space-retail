"""Export analysed sessions as static files for the website in web/.

    python scripts/export_web.py            # data and videos
    python scripts/export_web.py --data     # data only, a few seconds

Only public clips are exported. A session filmed in a real shop must never be added here:
people the detector misses are not blurred.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from space_retail.analytics import Analysis, drop_short_tracks  # noqa: E402
from space_retail.compare import compare  # noqa: E402
from space_retail.insights import generate, profiles  # noqa: E402
from space_retail.lang import set_lang  # noqa: E402
from space_retail.pipeline import blur_boxes, blur_head, probe  # noqa: E402
from space_retail.session import Session, list_sessions  # noqa: E402
from space_retail.simulate import simulate_store  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
DATA = ROOT / "web" / "public" / "data"
MEDIA = ROOT / "web" / "public" / "media"
EXPECTED = ROOT / "web" / "src" / "lib" / "expected.json"
COMPARISON = ROOT / "web" / "src" / "lib" / "comparison.json"

# web id -> (session name, source video, blur heads, zone names)
CLIPS = {
    "supermarket": ("Supermarché de synthèse (NVIDIA)", "nvidia-scene071-cam0645/video.mp4", False, {
        "z1": ("Shelf 1", "Rayon 1"), "z2": ("Shelf 2", "Rayon 2"),
        "z3": ("Shelf 3", "Rayon 3"), "z4": ("Shelf 4", "Rayon 4")}),
    "tableware": ("Vaisselle (clip Intel)", "store-aisle-detection.mp4", True, {
        "z1": ("Left, front", "Gauche, avant"), "z2": ("Left, back", "Gauche, fond"),
        "z3": ("Right, front", "Droite, avant"), "z4": ("Right, back", "Droite, fond")}),
}
X264 = ["-an", "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]


def find(name: str) -> Session:
    for path in list_sessions().values():
        if json.loads((path / "meta.json").read_text(encoding="utf-8"))["name"] == name:
            return Session.load(path)
    raise SystemExit(f"Session not found: {name}")


def export_data(clip: str, s: Session, names: dict) -> dict:
    tracks = []
    for track_id, g in drop_short_tracks(s.tracks).sort_values("t").groupby("track_id"):
        box = g[["x1", "y1", "x2", "y2"]].to_numpy()
        foot = np.stack([(box[:, 0] + box[:, 2]) / 2, box[:, 3]], axis=1)
        foot = np.rint(foot).clip(0, [s.width - 1, s.height - 1])
        k = np.rint(g.t.to_numpy() / s.sample_dt)
        assert np.abs(k * s.sample_dt - g.t).max() < 0.01, "samples are not evenly spaced"
        # sample index, foot x, foot y, box left, box top, box right
        rows = np.column_stack([k, foot, np.rint(box[:, :3])]).astype(int)
        tracks.append({"id": int(track_id), "samples": rows.ravel().tolist()})
    data = {
        "id": clip, "width": s.width, "height": s.height,
        "duration": round(s.duration, 3), "dt": s.sample_dt,
        "zones": [{"id": z.id, "kind": z.kind, "name": dict(zip(("en", "fr"), names[z.id])),
                   "polygon": [[round(x, 4), round(y, 4)] for x, y in z.polygon]} for z in s.zones],
        "tracks": tracks,
        "gestures": [{"track": int(a.track_id), "start": round(a.t_start, 2), "end": round(a.t_end, 2),
                      "zone": a.zone_id} for a in s.actions.itertuples()],
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"{clip}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                                       encoding="utf-8")
    a = Analysis(s)
    m = a.transitions()
    return {  # what the browser version must reproduce
        "n_tracks": a.n_tracks, "funnel": [n for _, n in a.funnel()],
        "zones": json.loads(a.zone_stats[["zone_id", "visitors", "stoppers", "median_stop",
                                          "total_dwell"]].to_json(orient="records")),
        "transitions": m.to_numpy().tolist(),
        "profiles": [p.label for p in profiles(a)],
        "insights": [i.title for i in generate(a)],
    }


def export_video(clip: str, s: Session, source: Path, blur: bool) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    MEDIA.mkdir(parents=True, exist_ok=True)
    out = MEDIA / f"{clip}.mp4"
    quiet = [ffmpeg, "-y", "-loglevel", "error"]
    if not blur:
        subprocess.run([*quiet, "-i", str(source), "-t", str(s.duration), "-vf",
                        "fps=15,scale=1280:-2,eq=gamma=1.3",  # the original is very dark
                        "-crf", "30", *X264, str(out)], check=True)
    else:
        info = probe(source)
        stride = round(s.sample_dt * info.fps)
        boxes = blur_boxes(s.tracks, stride)
        width = min(info.width, 1280)
        height = round(info.height * width / info.width / 2) * 2
        pipe = subprocess.Popen(
            [*quiet, "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
             "-r", str(info.fps), "-i", "-", "-crf", "27", *X264, str(out)], stdin=subprocess.PIPE)
        cap = cv2.VideoCapture(str(source))
        for f in range(round(s.duration * info.fps)):
            ok, frame = cap.read()
            if not ok:
                break
            before = f - f % stride  # boxes exist on sampled frames; cover the gap up to the next one
            for box in boxes.get(before, []) + boxes.get(before + stride, []):
                blur_head(frame, *box)
            pipe.stdin.write(cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA).tobytes())
        cap.release()
        pipe.stdin.close()
        if pipe.wait():
            raise SystemExit("ffmpeg failed")
    subprocess.run([*quiet, "-ss", "4", "-i", str(out), "-frames:v", "1", "-q:v", "4",
                    str(MEDIA / f"{clip}.jpg")], check=True)


def comparison() -> dict:
    """The simulated store filmed twice: after a real change, and with nothing changed."""
    def rows(changed: bool) -> list[dict]:
        found = {}
        for lang in ("en", "fr"):
            set_lang(lang)
            found[lang] = compare(Analysis(simulate_store()),
                                  Analysis(simulate_store(seed=8, changed=changed)))
        set_lang("en")
        return [{"name": {"en": en.name, "fr": fr.name}, "metric": en.metric,
                 "before": list(en.before), "after": list(en.after),
                 "low": round(en.low, 3), "high": round(en.high, 3), "verdict": en.verdict}
                for en, fr in zip(found["en"], found["fr"])]
    return {"changed": rows(True), "same": rows(False)}


def main() -> None:
    COMPARISON.write_text(json.dumps(comparison(), ensure_ascii=False, indent=1), encoding="utf-8")
    expected = {}
    for clip, (name, source, blur, names) in CLIPS.items():
        s = find(name)
        expected[clip] = export_data(clip, s, names)
        if "--data" not in sys.argv:
            export_video(clip, s, SAMPLES / source, blur)
        print(clip, expected[clip]["n_tracks"], "tracks")
    EXPECTED.parent.mkdir(parents=True, exist_ok=True)
    EXPECTED.write_text(json.dumps(expected, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
