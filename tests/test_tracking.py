import numpy as np

from space_retail.tracking import ColourTracker

RED, BLUE, GREY = (0, 0, 200), (200, 0, 0), (120, 120, 120)


def run(paths, frames, colours, missing=()):
    """paths: functions frame -> x. Returns {frame: {person: track id}}."""
    tracker, seen = ColourTracker(), {}
    for f in range(frames):
        image = np.full((300, 900, 3), 255, np.uint8)
        boxes, who = [], []
        for n, (path, colour) in enumerate(zip(paths, colours)):
            if (n, f) in missing:
                continue
            x = int(path(f))
            image[80:200, x:x + 50] = colour
            boxes.append((x, 80, x + 50, 200, .9, 0))
            who.append(x)
        people = tracker.track(image, np.array(boxes, np.float32).reshape(-1, 6))
        found = {}
        for tid, x1, *_ in people:
            n = int(np.argmin([abs(path(f) - x1) for path in paths]))
            found[n] = tid
        seen[f] = found
    return seen


def test_one_walker_keeps_one_number():
    seen = run([lambda f: 20 + 25 * f], 25, [RED])
    assert {v for s in seen.values() for v in s.values()} == {1}


def test_people_who_cross_while_hidden_do_not_swap_numbers():
    # They meet, are missed for 2 frames, then each goes back the way they came.
    left = lambda f: 200 + 10 * min(f, 24 - f)
    right = lambda f: 445 - 10 * min(f, 24 - f)
    gone = {(n, f) for n in (0, 1) for f in (12, 13)}
    seen = run([left, right], 25, [RED, BLUE], gone)
    first, second = ({s[n] for s in seen.values() if n in s} for n in (0, 1))
    assert first and second and not first & second


def test_a_place_taken_by_someone_else_gets_a_new_number():
    a = run([lambda f: 300, lambda f: 300], 20, [RED, BLUE],
            {(1, f) for f in range(10)} | {(0, f) for f in range(10, 20)})
    ids = [set(a[f].values()) for f in (8, 18)]
    assert ids[0] and ids[1] and not ids[0] & ids[1]


def test_empty_frames_are_fine():
    tracker = ColourTracker()
    image = np.zeros((100, 100, 3), np.uint8)
    for _ in range(3):
        assert tracker.track(image, np.zeros((0, 6), np.float32)) == []
