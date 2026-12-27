"""The cover (thumbnail) of a clip: the moment, the streamer as the webcam showed them that day, and a few big words."""

import shutil
import uuid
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
KINDS = ("split", "card", "close", "front", "scene")
TURNS = KINDS[:3]  # taken in turn, so that covers next to each other differ; these show the webcam picture uncut
MIDDLE = {"split": 1080, "card": 1650, "close": 1120, "front": 1600, "scene": 1540}  # where the words are, their middle
TILT = {"split": 3, "close": -3}
SEAM = 1080  # between the two pictures of "split" and "close"
YELLOW = "#FFE11A"  # every second cover, the streamer's colour on the others
ALIKE = 0.3  # measured 2026-12-26 on 12 clips: the same room 0.43 and more, a desktop or a game 0.14 and less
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


def words_ass(text: str, profile: Profile, colour: str = "", middle: int = 1600, tilt: float = 0) -> str:
    lines = [escape(line) for line in cover_lines(text, profile.language)]
    colour = colour or profile.accent
    ink = ink_on(colour)
    if colour == profile.accent and colour[5:].upper() > "C0":
        ink = "#FFFFFF"  # on blue and purple white is what people know
    boxed = min((fit(line, 176, 10) for line in lines[1:] or lines), default=0)
    plain = fit(lines[0], 176, 10) if len(lines) > 1 else 0
    high = round(plain * 0.96) + round(boxed * 0.98) * len(lines[1:] or lines)
    middle = min(max(middle, 140 + high // 2), WORDS_END - high // 2)
    turn, y = rf"\org({W // 2},{middle})\frz{tilt}", middle + high // 2
    out = head(colour, CaptionStyle())
    for line in reversed(lines[1:] or lines):
        y -= round(boxed * 0.98)
        out += event(1, 0, 9, rf"\an5\pos({W // 2},{y + boxed // 2}){turn}\fs{boxed}\1c&H{bgr(ink)}&", line, "Hook")
    if plain:
        tags = rf"\an5\pos({W // 2},{y - round(plain * 0.48)}){turn}\fn{FONT}\fs{plain}\bord12\3c&H000000&"
        out += event(2, 0, 9, tags, lines[0])
    return out


def webcam(frame, edit: dict):
    x, y, w, h = edit["cam"]
    high = round(min(h, w * 9 / 16) * 0.92)  # the first line of the chat is often measured with it
    return frame[y:y + high, x + 2:x + w - 2]


def best_look(pictures: list, detector):
    """The webcam picture that says most, and the face in it: a laugh or an open mouth before a calm face."""
    import cv2
    import numpy as np

    if not pictures:
        return None
    small = [cv2.cvtColor(cv2.resize(p, (64, 36), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for p in pictures]
    usual = np.median(small, axis=0)
    # the webcam goes away at times, and an icon on the desktop has a face too
    pictures = [p for p, s in zip(pictures, small, strict=True) if np.corrcoef(s.ravel(), usual.ravel())[0, 1] > ALIKE]

    mouths = face_detector("smile")
    best, most = None, -1.0
    for picture in pictures:
        face = biggest_face(picture, detector)
        if not face:
            continue
        x, y, w, h = face
        mouth = cv2.cvtColor(picture[y + int(h * 0.62):y + int(h * 0.95), x + w // 4:x + w - w // 4], cv2.COLOR_BGR2HSV)
        vivid, light = mouth[..., 1], mouth[..., 2].astype(np.float32)
        teeth = (vivid < 70) & (light > np.median(light) * 0.9)
        value = 3 * teeth.mean() + (light < np.median(light) * 0.35).mean()
        lower = cv2.resize(cv2.cvtColor(picture[y + h // 2:y + h, x:x + w], cv2.COLOR_BGR2GRAY), None, fx=2, fy=2)
        if not len(mouths.detectMultiScale(lower, 1.1, 12)):
            value *= 0.1  # seen from the side, or a hand in front
        if value > most:
            best, most = (picture, face), value
    return best


def around(image, face, w: int, h: int, zoom: float, low: float):
    """A w x h picture with the face in it: `zoom` face heights tall, the face `low` of the way down."""
    import cv2

    high, wide = image.shape[:2]
    tall = min(high, wide * h / w, face[3] * zoom)
    broad = tall * w / h
    x = min(max(face[0] + face[2] / 2 - broad / 2, 0), wide - broad)
    y = min(max(face[1] + face[3] / 2 - tall * low, 0), high - tall)
    part = image[round(y):round(y + tall), round(x):round(x + broad)]
    grown = cv2.resize(part, (w, h), interpolation=cv2.INTER_LANCZOS4)
    calm = cv2.bilateralFilter(grown, 7, 18, 5)  # no squares of the video when it is this large
    return cv2.convertScaleAbs(cv2.addWeighted(calm, 1.7, cv2.GaussianBlur(calm, (0, 0), 3), -0.7, 0), alpha=1.1, beta=10)


def in_a_room(cut, accent: str):
    """An added photo in front of the streamer's colour, for the covers that show a whole picture."""
    import cv2
    import numpy as np

    colour = np.float32([int(accent[i:i + 2], 16) for i in (5, 3, 1)])
    y, x = np.mgrid[:PORTRAIT_H, :W].astype(np.float32)
    light = np.clip(1.1 - np.hypot(x - FACE_X, y - FACE_Y) / 900, 0.15, 1)[..., None]
    alpha = cut[..., 3:].astype(np.float32) / 255
    room = cut[..., :3] * alpha + colour * light * (1 - alpha)
    face = (FACE_X - FACE_W // 2, FACE_Y - FACE_W // 2, FACE_W, FACE_W)
    return cv2.GaussianBlur(room, (0, 0), 0.8).astype(np.uint8), face


def panels(kind: str, frame, edit: dict, look, up: int = 0):
    """Every kind but "front". `look`: a picture of the streamer and the face in it. `up`: as in compose()."""
    import cv2
    import numpy as np

    rows = np.arange(H, dtype=np.float32)[:, None, None]
    if kind in ("split", "close"):
        top, rest = SEAM, H - SEAM
        above = kind == "close"
        scene = cv2.resize(bright(game(frame, edit, rest if above else top)), (W, rest if above else top),
                           interpolation=cv2.INTER_CUBIC)
        person = around(*look, W, top if above else rest, *((1.9, 0.4) if above else (2.4, 0.62)))
        picture = np.vstack([person, scene] if above else [scene, person])
        picture[SEAM - 7:SEAM + 7] = 255
        return picture
    picture = cv2.resize(bright(game(frame, edit, H)), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    dark = np.clip((rows - (1250 if kind == "scene" else 1100)) / 500, 0, 1) * 0.75
    picture *= 1 - dark
    if kind == "card":
        w, h, edge = 760, 570, 14
        card = cv2.copyMakeBorder(around(*look, w, h, 2.3, 0.5), edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=(255,) * 3)
        turn = cv2.getRotationMatrix2D((card.shape[1] / 2, card.shape[0] / 2), 4, 1)
        turn[:, 2] += (W / 2 - card.shape[1] / 2, 1200 - up - card.shape[0] / 2)
        there = cv2.warpAffine(np.ones(card.shape[:2], np.float32), turn, (W, H), flags=cv2.INTER_LINEAR)[..., None]
        shadow = cv2.GaussianBlur(np.roll(there[..., 0], 18, 0), (0, 0), 22)[..., None]
        picture *= 1 - 0.6 * shadow
        picture = picture * (1 - there) + cv2.warpAffine(card, turn, (W, H), flags=cv2.INTER_CUBIC) * there
    return np.clip(picture, 0, 255).astype(np.uint8)


def make(src: Path, out: Path, clip: dict, profile: Profile, ctx: Context, turn: int = 0, others: tuple = (),
         sure: bool = True) -> None:
    """Everything the streamer did not choose is chosen here. `turn`: how many clips of the stream come before this one.
    `others`: (footage, edit) of the stream's clips that show the webcam, for clips that do not.
    `sure`: the clip's own webcam frame is right; if not, the faces of `others` come first."""
    import cv2
    import numpy as np

    edit, chosen = clip["edit"], clip.get("cover") or {}

    def moment(key: str) -> list[float]:
        return [min(chosen[key], max(0, clip.get("src_length", chosen[key]) - 0.2))]  # there is no picture at the very end

    def spread(edit: dict, n: int = SAMPLES) -> list[float]:
        return [edit["start"] + (edit["end"] - edit["start"]) * (i + 0.5) / n for i in range(n)]

    sampled, detector, known = frames(src, spread(edit)), face_detector(), portraits()
    who, look, mine, cut = chosen.get("face"), None, None, None
    if who is None and chosen.get("kind") == "front" and known:  # a webcam picture is too small to be cut out well
        who = known[turn % len(known)]
    if who in known:
        cut = cv2.imdecode(np.frombuffer((folder() / f"{who}.png").read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
        look = in_a_room(cut, profile.accent)
    elif who != "none":
        if edit["layout"] == "cam" and edit["cam"]:
            seen = [webcam(f, edit) for f in frames(src, moment("look"))] if chosen.get("look") is not None else []
            look = seen and best_look(seen, detector)
            mine = None if look else best_look([webcam(f, edit) for f in sampled], detector)
            look = look or (mine if sure else None)
        if others and not look:
            at = turn % len(others)
            near = [best_look([webcam(f, other) for f in frames(path, spread(other))], detector)
                    for path, other in (others[at:] + others[:at])[:2]]
            look = best_look([found[0] for found in near if found], detector)  # the better of two
        look = look or mine
    kind = chosen.get("kind") or TURNS[turn % len(TURNS)]
    if not look:
        kind = "scene"
    if kind == "front" and cut is None:
        cut = portrait(look[0], detector)
        kind = kind if cut is not None else "card"
    high = {"split": SEAM, "close": H - SEAM, "front": SCENE_H}.get(kind, H)
    if chosen.get("at") is not None:
        frame = frames(src, moment("at"))[0]
    else:
        frame = max(sampled, key=lambda f: liveliness(game(f, edit, high), detector))
    ctx.check()
    text = edit["hook"] if chosen.get("text") is None else chosen["text"]
    up = 170 if len(cover_lines(text, profile.language)) > 2 else 0
    if kind == "front":
        picture = compose(game(frame, edit, high), cut, profile.accent, up)
    else:
        picture = panels(kind, frame, edit, look, up)
    colour = chosen.get("colour") or (YELLOW if turn % 2 else profile.accent)
    middle = MIDDLE[kind] + (110 if up and kind == "close" else 0) if chosen.get("y") is None else round(chosen["y"] * H)
    work = out.parent / f"cover-{uuid.uuid4().hex[:8]}"
    (work / "fonts").mkdir(parents=True)
    try:
        shutil.copy(fonts.get("black")["path"], work / "fonts")
        (work / "picture.png").write_bytes(cv2.imencode(".png", picture)[1].tobytes())
        (work / "words.ass").write_text(words_ass(text, profile, colour, middle, TILT.get(kind, 0)), "utf-8")
        # drawn on rgb, white comes out grey
        ffmpeg(["-i", "picture.png", "-vf", "format=yuv444p,ass=words.ass:fontsdir=fonts", "-frames:v", 1, "cover.png"],
               ctx, cwd=work)
        picture = cv2.imdecode(np.frombuffer((work / "cover.png").read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        (work / "cover.jpg").write_bytes(cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tobytes())
        (work / "cover.jpg").replace(out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
