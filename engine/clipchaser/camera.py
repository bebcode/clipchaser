"""Find the streamer's webcam in a clip: first the face, then the real edges of the frame around it."""

import itertools
import statistics
from pathlib import Path

FACE_MIN, FACE_MAX = 45, 150  # webcam face width in a 1080p frame; bigger faces are game characters
CAM_PER_FACE = 4.5  # webcam width / face width (head-and-shoulders framing)
FACE_STILL = 10  # px; a face moving less than this is a poster, a menu icon or an idle game character
EDGE_STABLE = 0.6  # an edge seen in this share of frames is part of the layout, not the content
BORDER_MIN = 0.45  # a side must be a stable line along this share of its length
LINE_MIN = 0.4  # the better of the top and the bottom, once two clips agree on the frame: in a dark game the other one is lost
SCREEN_EDGE = 0.5  # score of the screen edge as a side; below a real border
CAM_ASPECT = (1.6, 1.95)

Box = tuple[int, int, int, int]


def lonely_faces(faces, reach=3):
    """Drop faces with another face within `reach` face widths: those are icon grids (hair or outfit menus)."""
    return [f for f in faces if not any(g is not f and abs(f[0] - g[0]) < reach * f[2] and abs(f[1] - g[1]) < reach * f[3]
                                        for g in faces)]


def pick_cam_face(frames, samples):
    """frames: per sampled frame, a list of (x, y, w, h) faces. Group faces by distance across frames and
    return the webcam's faces: seen in at least half the frames, moving like a person, most often seen."""
    tracks = []  # each: list of faces, at most one per frame
    for faces in frames:
        used = set()
        for f in faces:
            cx, cy = f[0] + f[2] / 2, f[1] + f[3] / 2
            for i, t in enumerate(tracks):
                tx, ty, tw = (statistics.median(v) for v in zip(*[(a + c / 2, b + d / 2, c) for a, b, c, d in t], strict=True))
                if i not in used and abs(cx - tx) < 1.5 * tw and abs(cy - ty) < 1.5 * tw:
                    t.append(f)
                    used.add(i)
                    break
            else:
                tracks.append([f])
                used.add(len(tracks) - 1)
    best = None
    for t in tracks:
        if len(t) * 2 < samples:
            continue
        moves = statistics.pstdev([a + c / 2 for a, b, c, d in t]) + statistics.pstdev([b + d / 2 for a, b, c, d in t])
        if moves >= FACE_STILL and (best is None or len(t) > len(best)):
            best = t
    return best


def sample(path: Path, start: float, end: float | None, samples: int = 9) -> list:
    """Evenly spread frames, grey, 1920x1080."""
    import cv2

    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        first = start * fps
        last = min(end * fps, total) if end else total
        grays = []
        for k in range(samples):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(first + (last - first) * (k + 0.5) / samples))
            ok, frame = cap.read()
            if ok:
                grays.append(cv2.cvtColor(cv2.resize(frame, (1920, 1080)), cv2.COLOR_BGR2GRAY))
        return grays
    finally:
        cap.release()


def find_cam(path: Path, start: float = 0, end: float | None = None, known: list[Box] = ()) -> tuple[Box | None, bool, bool]:
    """The webcam as (x, y, w, h) in 1920x1080 pixels, whether it has a real frame, and whether that was measured here,
    around a face, and not only looked for: a frame copied from another clip says nothing about that one.
    A face without a frame may just as well be a game character. `known`: frames measured in other clips of the stream,
    for the clips where the streamer looks away."""
    grays = sample(path, start, end)
    face_box, framed = cam_by_face(grays)
    if framed:
        return face_box, True, True
    box = cam_by_size(grays, known, face_box)
    if box and face_box and not holds(box, face_box):  # a faint frame somewhere else than the face
        each = [k for i, k in enumerate(known) if not any(alike(k, other) for other in known[:i])]
        box = cam_by_size(grays, each)
    if box:
        return box, True, False
    half = len(grays) // 2  # a webcam that is switched on or off during the clip
    for part in (grays[half:], grays[:half + 1]):
        box, framed = cam_by_face(part)
        if framed:
            return box, True, True
    return face_box, False, False


def alike(a: Box, b: Box) -> bool:
    """The same webcam: only its height on the screen may differ."""
    return all(abs(a[i] - b[i]) <= 6 for i in (0, 2, 3))


def usual_frame(cams: list[Box]) -> tuple[Box | None, int]:
    """The frame most clips of a stream agree on, and how many do."""
    if not cams:
        return None, 0
    votes = [sum(alike(a, b) for b in cams) for a in cams]
    return cams[votes.index(max(votes))], max(votes)


def holds(a: Box, b: Box) -> bool:
    """The middle of b is in a: both were measured around the same face."""
    return all(a[i] < b[i] + b[i + 2] / 2 < a[i] + a[i + 2] for i in (0, 1))


def stable_edges(grays, x0: int = 0, y0: int = 0, x1: int = 1920, y1: int = 1080):
    """Edges that stay in place while the picture changes."""
    import cv2
    import numpy as np

    # low thresholds: a dark webcam next to a dark game or chat gives a faint border
    stable = sum((cv2.Canny(g[y0:y1, x0:x1], 20, 60) > 0).astype(np.float32) for g in grays) / len(grays)
    stable = stable >= EDGE_STABLE
    return stable | np.roll(stable, 1, 0) | np.roll(stable, 1, 1)  # forgive 1 px wobble


def cam_by_size(grays, known: list[Box], face: Box | None = None) -> Box | None:
    """Look for a frame of a known size and column at any height: streamers slide the webcam up and down.
    `face`: a webcam guessed around a face. Only a frame that holds it may be faint: a game has lines everywhere."""
    import numpy as np

    if not grays or not known:
        return None
    stable = stable_edges(grays).astype(np.float32)
    best, best_score, faint = None, BORDER_MIN, []
    for x, _, w, h in {tuple(k) for k in known}:
        sure = sum(alike((x, 0, w, h), k) for k in known) >= 2
        rows = stable[:, x:x + w].mean(axis=1)
        # every side that is not the edge of the screen must be there; the weakest one is the score
        sides = [stable[:, max(0, c - 2):c + 3].max(axis=1) for c in (x, x + w) if 5 < c < 1915]
        for y in range(0, 1080 - h + 1):
            lines = [rows[max(0, r - 2):r + 3].max() for r in (y, y + h) if 5 < r < 1075]
            upright = [side[y:y + h].mean() for side in sides]
            score = min([*lines, *upright], default=0)
            if score > best_score:
                best, best_score = (x, y, w, h), score
            if sure and upright and lines and min(upright) >= BORDER_MIN and max(lines) >= LINE_MIN:
                if face and holds((x, y, w, h), face):
                    faint.append((max(lines) + min(upright), (x, y, w, h)))
    return best or max(faint, default=(0, None))[1]


def face_detector(kind: str = "frontalface_default"):
    import cv2

    # read by us: OpenCV cannot open a file when its folder has letters such as "ş" on Windows
    faces_file = Path(cv2.data.haarcascades, f"haarcascade_{kind}.xml").read_text("utf-8")
    store = cv2.FileStorage(faces_file, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
    detector = cv2.CascadeClassifier()
    detector.read(store.getFirstTopLevelNode())
    return detector


def cam_by_face(grays) -> tuple[Box | None, bool]:
    detector = face_detector()
    frames = []
    for gray in grays:
        found = detector.detectMultiScale(gray, 1.1, 6, minSize=(FACE_MIN, FACE_MIN), maxSize=(FACE_MAX, FACE_MAX))
        frames.append(lonely_faces([tuple(int(v) for v in f) for f in found]))
    faces = pick_cam_face(frames, len(grays))
    if not faces:
        return None, False
    fx, fy, fw, fh = (statistics.median(v) for v in zip(*faces, strict=True))
    w = int(fw * CAM_PER_FACE)
    h = w * 9 // 16
    x = int(min(max(0, fx + fw / 2 - w / 2), 1920 - w))
    y = int(min(max(0, fy + fh / 2 - h * 0.45), 1080 - h))
    # measure only on frames where the webcam is where it usually is (scene changes move it a little)
    cx, cy = fx + fw / 2, fy + fh / 2
    same = [g for g, fs in zip(grays, frames, strict=True)
            if any(abs(a + c / 2 - cx) < fw / 2 and abs(b + d / 2 - cy) < fh / 2 for a, b, c, d in fs)]
    box = measure_cam_box(same or grays, (x, y, w, h), (fx, fy, fw, fh))
    return box or (x, y, w, h), box is not None


def border_candidates(profile, lo, hi, screen_edge=None, keep=6):
    """Strongest separated peaks of a stable-edge profile inside [lo, hi), as (position, score)."""
    import numpy as np
    lo, hi = max(lo, 0), min(hi, len(profile))
    out = []
    for i in np.argsort(profile[lo:hi])[::-1]:
        pos, score = lo + int(i), float(profile[lo + int(i)])
        if score < BORDER_MIN or len(out) == keep:
            break
        if all(abs(pos - p) > 5 for p, _ in out):
            out.append((pos, score))
    if screen_edge is not None:
        out.append((screen_edge, SCREEN_EDGE))
    return out


def measure_cam_box(grays, guess: Box, face) -> Box | None:
    """Find the real webcam frame around the face. The frame's sides stay in place while the picture inside
    and the game outside change, so they show up as long, stable straight edges. Of all side candidates, keep
    the box that holds the face, is about 16:9 and has the strongest sides. None when there is no such box."""
    gx, gy, gw, gh = guess
    fx, fy, fw, fh = (int(v) for v in face)
    pad = int(gw * 0.35)
    x0, y0 = max(0, gx - pad), max(0, gy - pad)
    x1, y1 = min(1920, gx + gw + pad), min(1080, gy + gh + pad)
    stable = stable_edges(grays, x0, y0, x1, y1)

    # columns: share of the guessed height that is a stable edge; rows: share of the guessed width
    cols = stable[gy - y0 + gh // 10:gy - y0 + gh - gh // 10, :].mean(axis=0)
    rows = stable[:, gx - x0 + gw // 10:gx - x0 + gw - gw // 10].mean(axis=1)
    fl, fr, ft, fb = fx - x0, fx + fw - x0, fy - y0, fy + fh - y0
    lefts = border_candidates(cols, fl - gw, fl - fw // 3, 0 if x0 == 0 else None)
    rights = border_candidates(cols, fr + fw // 3, fr + gw, x1 - x0 if x1 == 1920 else None)
    tops = border_candidates(rows, ft - gh, ft - fh // 4, 0 if y0 == 0 else None)
    bottoms = border_candidates(rows, fb + fh // 3, fb + int(gh * 1.2), y1 - y0 if y1 == 1080 else None)
    # one side may be missing (None): it is then computed from 16:9 and the three measured sides
    best, best_score = None, 0.0
    miss = [(None, 0.0)]
    for (le, sl), (r, sr), (t, st), (b, sb) in itertools.product(lefts + miss, rights + miss, tops + miss, bottoms + miss):
        if [le, r, t, b].count(None) > 1:
            continue
        if le is None:
            le = r - (b - t) * 16 / 9
        elif r is None:
            r = le + (b - t) * 16 / 9
        elif t is None:
            t = b - (r - le) * 9 / 16
        elif b is None:
            b = t + (r - le) * 9 / 16
        w, h = r - le, b - t
        if h <= 0 or not CAM_ASPECT[0] < w / h < CAM_ASPECT[1] or not 3 * fw < w < 6.5 * fw:
            continue
        if not (le <= fl and r >= fr and t <= ft and b >= fb):
            continue  # the box must hold the face
        if x0 + le < -5 or y0 + t < -5 or x0 + r > 1925 or y0 + b > 1085:
            continue  # a computed side cannot be off the screen
        if not (0.25 < ((ft + fb) / 2 - t) / h < 0.8 and 0.15 < ((fl + fr) / 2 - le) / w < 0.85):
            continue  # a webcam frames the head near the middle, not at an edge
        if sl + sr + st + sb > best_score:
            left, top = max(0, x0 + le), max(0, y0 + t)
            best, best_score = (left, top, min(w, 1920 - left), min(h, 1080 - top)), sl + sr + st + sb
    return best and tuple(int(v) for v in best)
