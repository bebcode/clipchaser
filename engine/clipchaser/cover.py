"""The cover (thumbnail) of a clip: the moment on top, the streamer large in front of it, a few big words across the chest."""

import shutil
import uuid
import zlib
from pathlib import Path

from . import config, fonts
from .camera import face_detector
from .captions import FONT, H, W, bgr, escape, event, fit, head, hook_lines, ink_on
from .config import CaptionStyle, Profile
from .media import Context, MediaError, ffmpeg

SCENE_H = 1300  # the game fills the cover down to here
FACE_W, FACE_X, FACE_Y = 500, W // 2, 450  # the streamer's face in a portrait: always the same size and place
PORTRAIT_H = 1160
WORDS_END = 1790  # lower edge of the words; the upload pages write over what is below
LONG = 12  # letters; a longer second line is broken once more, so that it stays big
SAMPLES = 16
WORK_W = 640  # cutting out does not get better above this, only slower


def folder() -> Path:
    """Portraits of the streamer, already cut out."""
    return config.DATA / "faces"


def portraits() -> list[str]:
    return [p.stem for p in sorted(folder().glob("*.png"), key=lambda p: p.stat().st_mtime)]


def add_portrait(data: bytes) -> str:
    import cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        raise MediaError("bad_image")
    if max(image.shape[:2]) > 2560:
        part = 2560 / max(image.shape[:2])
        image = cv2.resize(image, None, fx=part, fy=part, interpolation=cv2.INTER_AREA)
    cut = portrait(image)
    if cut is None:
        raise MediaError("no_face")
    folder().mkdir(parents=True, exist_ok=True)
    id = uuid.uuid4().hex[:12]
    (folder() / f"{id}.png").write_bytes(cv2.imencode(".png", cut)[1].tobytes())
    return id


def biggest_face(image, detector) -> tuple[int, int, int, int] | None:
    import cv2

    least = max(40, image.shape[0] // 8)
    found = detector.detectMultiScale(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), 1.05, 5, minSize=(least, least))
    return max((tuple(int(v) for v in f) for f in found), key=lambda f: f[2], default=None)


def portrait(image, detector=None):
    """The person cut out of a picture, as BGRA with the face at FACE_X, FACE_Y. None: there is no face."""
    import cv2
    import numpy as np

    small = cv2.resize(image, (WORK_W, round(image.shape[0] * WORK_W / image.shape[1])), interpolation=cv2.INTER_AREA)
    face = biggest_face(small, detector or face_detector())
    if not face:
        return None
    mask = person(small, face)
    x, y, w, h = (v * image.shape[1] / WORK_W for v in face)
    scale = FACE_W / w
    place = np.float32([[scale, 0, FACE_X - (x + w / 2) * scale], [0, scale, FACE_Y - (y + h / 2) * scale]])
    colour = cv2.warpAffine(image, place, (W, PORTRAIT_H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    grown = cv2.resize(mask, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_CUBIC)
    # the body goes on below the picture: the end of a webcam frame must not show as a straight cut
    alpha = cv2.warpAffine(grown, place, (W, PORTRAIT_H), flags=cv2.INTER_LINEAR)
    bottom = round((image.shape[0] - y - h / 2) * scale + FACE_Y) - 3
    if 0 < bottom < PORTRAIT_H:
        alpha[bottom:] = alpha[bottom - 1]
        colour[bottom:] = cv2.GaussianBlur(colour[bottom - 1:bottom], (0, 0), 60)  # no stripes of what was on the edge
    alpha = cv2.GaussianBlur(alpha, (0, 0), 4).astype(np.float32)
    alpha = np.clip((alpha - 140) * 3 + 128, 0, 255).astype(np.uint8)  # a little inside, so no light of the room stays
    return np.dstack([colour, alpha])


def person(image, face):
    """Mask of the person with this face. Head and shoulders are where they are on everybody; GrabCut finds the edge."""
    import cv2
    import numpy as np

    height, width = image.shape[:2]
    x, y, w, h = face
    cx, cy = x + w // 2, y + h // 2

    def shape(*points):
        right = [(cx + int(a * w), cy + int(b * h) if b is not None else height) for a, b in points]
        return np.array([*right, *((2 * cx - px, py) for px, py in reversed(right))])

    hue, vivid, light = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    skin = (hue < 20) & (vivid > 45) & (vivid < 170) & (light > 110)
    lamp = (hue > 88) & (hue < 176) & (vivid > 140) & (light > 45)  # blue to pink: gaming lights and chairs
    # nobody is wider than this, except for a raised hand
    outer = np.zeros((height, width), np.uint8)
    cv2.ellipse(outer, (cx, cy - h // 8), (int(w * 0.95), int(h * 1.1)), 0, 0, 360, 1, -1)
    cv2.fillPoly(outer, [shape((0.6, 0.6), (0.95, 0.85), (1.3, 1.1), (1.55, 1.6), (1.65, None))], 1)
    mask = np.where(outer > 0, cv2.GC_PR_FGD, np.where(skin, cv2.GC_PR_BGD, cv2.GC_BGD)).astype(np.uint8)
    mask[:max(0, y - h // 2)] = cv2.GC_BGD
    mask[lamp] = cv2.GC_BGD
    cv2.ellipse(mask, (cx, cy), (w // 2, int(h * 0.6)), 0, 0, 360, cv2.GC_FGD, -1)
    cv2.fillPoly(mask, [shape((0.35, 0.8), (0.9, 1.3), (1.1, None))], cv2.GC_FGD)
    cv2.grabCut(image, mask, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
    found = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    found = cv2.morphologyEx(found, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    _, parts = cv2.connectedComponents(found)
    found = (parts == parts[min(cy, height - 1), cx]).astype(np.uint8)
    found = cv2.morphologyEx(found, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    outlines, _ = cv2.findContours(found, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return cv2.drawContours(np.zeros_like(found), outlines, -1, 255, -1)  # without the holes under a headset


def frames(src: Path, times: list[float]) -> list:
    import cv2

    cap, out = cv2.VideoCapture(str(src)), []
    try:
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if ok:
                out.append(cv2.resize(frame, (1920, 1080)))
    finally:
        cap.release()
    if not out:
        raise MediaError("cover")
    return out


def game(frame, edit: dict, high: int):
    """The part of the frame a cover of this height shows."""
    w = round(1080 * W / high)
    x = round(edit["game_x"] * (1920 - w))
    if edit["cam"] and edit["cam"][2] < 1920 - w:  # beside the webcam
        left, right = edit["cam"][0], edit["cam"][0] + edit["cam"][2]
        if x < right and x + w > left:
            x = right if 1920 - right >= w else max(0, left - w)
    return frame[:, x:x + w]


def liveliness(image, detector) -> float:
    """Which of several frames makes the better picture: somebody is in it, and it is bright, colourful and sharp."""
    import cv2
    import numpy as np

    small = cv2.resize(image, (240, 290), interpolation=cv2.INTER_AREA)
    _, vivid, light = cv2.split(cv2.cvtColor(small, cv2.COLOR_BGR2HSV))
    sharp = cv2.Laplacian(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), cv2.CV_64F).std()
    half = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)[:360]  # lower is the streamer
    faces = detector.detectMultiScale(cv2.createCLAHE(3).apply(cv2.cvtColor(half, cv2.COLOR_BGR2GRAY)), 1.1, 5, minSize=(32, 32))
    who = min(60, sum(int(f[2]) for f in faces))
    return float(who + light.std() + 0.5 * light.mean() + 0.3 * (vivid * (light / 255)).mean() + 2 * np.sqrt(sharp))


def bright(image):
    """Games are dark, and a cover is seen small."""
    import cv2
    import numpy as np

    tone = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    tone[..., 0] = cv2.createCLAHE(1.8, (4, 4)).apply(tone[..., 0])
    hsv = cv2.cvtColor(cv2.cvtColor(tone, cv2.COLOR_LAB2BGR), cv2.COLOR_BGR2HSV).astype(np.float32)
    mean = max(hsv[..., 2].mean() / 255, 0.06)
    hsv[..., 2] = 255 * (hsv[..., 2] / 255) ** min(1, np.log(0.46) / np.log(mean))
    hsv[..., 1] = np.minimum(255, hsv[..., 1] * 1.3)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def compose(scene, person_cut, accent: str, up: int = 0):
    """`up`: how far the streamer stands higher, to keep the mouth free of a third line."""
    import cv2
    import numpy as np

    colour = np.float32([int(accent[i:i + 2], 16) for i in (5, 3, 1)])
    high = SCENE_H if person_cut is not None else H
    picture = np.zeros((H, W, 3), np.float32)
    picture[:high] = cv2.resize(bright(scene), (W, high), interpolation=cv2.INTER_CUBIC)
    rows = np.arange(H, dtype=np.float32)[:, None, None]
    if person_cut is not None:
        top = H - PORTRAIT_H - up
        person_cut = np.pad(person_cut, ((0, up), (0, 0), (0, 0)), "edge")
        shape = np.zeros((H, W), np.float32)
        shape[top:] = person_cut[..., 3] / 255
        body = np.zeros_like(picture)
        body[top:] = person_cut[..., :3]
        soft = cv2.GaussianBlur(body, (0, 0), 3)
        body = np.clip((body + 0.6 * (body - soft) - 128) * 1.08 + 142, 0, 255)
        fade = np.clip((rows - 900) / 400, 0, 1)  # the scene ends in the streamer's colour
        picture = picture * (1 - fade) + colour * 0.35 * fade
        glow = cv2.GaussianBlur(cv2.resize(shape, (W // 4, H // 4)), (0, 0), 16)
        glow = cv2.resize(glow, (W, H))[..., None]
        picture = picture * (1 - 0.85 * glow) + colour * 0.85 * glow
        rim = cv2.GaussianBlur(cv2.dilate(shape, np.ones((9, 9), np.uint8)), (0, 0), 1.2)[..., None]
        picture = picture * (1 - rim) + 255 * rim
        picture = picture * (1 - shape[..., None]) + body * shape[..., None]
    dark = np.clip((rows - (WORDS_END - 560)) / 300, 0, 1) * 0.78  # behind the words
    dark = dark + np.clip((rows - WORDS_END) / 60, 0, 1) * 0.2  # and what the game writes at the bottom
    return np.clip(picture * (1 - dark), 0, 255).astype(np.uint8)


def halves(line: str) -> list[str]:
    """Broken where both parts are most alike in length."""
    words = line.split()
    if len(words) < 2:
        return [line]
    cut = min(range(1, len(words)), key=lambda i: max(len(" ".join(words[:i])), len(" ".join(words[i:]))))
    return [" ".join(words[:cut]), " ".join(words[cut:])]


def cover_lines(text: str, language: str) -> list[str]:
    """The first line is plain, the others stand on the streamer's colour."""
    lines = hook_lines(text, language)
    if len(lines) == 1 and len(lines[0]) > LONG:
        lines = halves(lines[0])
    return [*lines[:-1], *halves(lines[-1])] if len(lines) == 2 and len(lines[1]) > LONG else lines


def words_ass(text: str, profile: Profile) -> str:
    lines = [escape(line) for line in cover_lines(text, profile.language)]
    out, y = head(profile.accent, CaptionStyle()), WORDS_END
    ink = "#FFFFFF" if ink_on(profile.accent) == "#FFFFFF" or profile.accent[5:].upper() > "C0" else "#111111"
    boxed = min((fit(line, 176, 10) for line in lines[1:] or lines), default=0)
    for line in reversed(lines[1:] or lines):
        y -= round(boxed * 0.98)
        out += event(1, 0, 9, rf"\an5\pos({W // 2},{y + boxed // 2})\fs{boxed}\1c&H{bgr(ink)}&", line, "Hook")
    if len(lines) > 1:
        size = fit(lines[0], 176, 10)
        out += event(2, 0, 9, rf"\an5\pos({W // 2},{y - round(size * 0.48)})\fn{FONT}\fs{size}\bord12\3c&H000000&", lines[0])
    return out


def make(src: Path, out: Path, clip: dict, profile: Profile, ctx: Context) -> None:
    """Everything the streamer did not choose is chosen here."""
    import cv2
    import numpy as np

    edit, chosen = clip["edit"], clip.get("cover") or {}
    start, end = edit["start"], edit["end"]
    spread = [start + (end - start) * (i + 0.5) / SAMPLES for i in range(SAMPLES)]
    sampled = frames(src, spread)
    known = portraits()
    who = chosen.get("face")
    if who not in (*known, "clip", "none"):
        # the same picture every time, but not the same one for every clip
        who = known[zlib.crc32(clip["id"].encode()) % len(known)] if known else "clip"
    cut, detector = None, face_detector()
    if who == "clip" and edit["layout"] == "cam" and edit["cam"]:
        x, y, w, h = edit["cam"]
        looks = [f[y:y + h, x:x + w] for f in sampled]
        faces = [(biggest_face(cv2.resize(p, (WORK_W, round(h * WORK_W / w))), detector), p) for p in looks]
        seen = [(f, p) for f, p in faces if f]
        if seen:
            best = max(seen, key=lambda s: cv2.Laplacian(cv2.cvtColor(s[1], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())[1]
            cut = portrait(best, detector)
    elif who in known:
        cut = cv2.imdecode(np.frombuffer((folder() / f"{who}.png").read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
    high = SCENE_H if cut is not None else H
    if chosen.get("at") is not None:
        scene = game(frames(src, [chosen["at"]])[0], edit, high)
    else:
        scene = max((game(f, edit, high) for f in sampled), key=lambda view: liveliness(view, detector))
    ctx.check()
    work = out.parent / f"cover-{uuid.uuid4().hex[:8]}"
    (work / "fonts").mkdir(parents=True)
    try:
        shutil.copy(fonts.get("black")["path"], work / "fonts")
        text = edit["hook"] if chosen.get("text") is None else chosen["text"]
        up = 170 if len(cover_lines(text, profile.language)) > 2 else 0
        (work / "picture.png").write_bytes(cv2.imencode(".png", compose(scene, cut, profile.accent, up))[1].tobytes())
        (work / "words.ass").write_text(words_ass(text, profile), "utf-8")
        # drawn on rgb, white comes out grey
        ffmpeg(["-i", "picture.png", "-vf", "format=yuv444p,ass=words.ass:fontsdir=fonts", "-frames:v", 1, "cover.png"],
               ctx, cwd=work)
        picture = cv2.imdecode(np.frombuffer((work / "cover.png").read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        (work / "cover.jpg").write_bytes(cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tobytes())
        (work / "cover.jpg").replace(out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
