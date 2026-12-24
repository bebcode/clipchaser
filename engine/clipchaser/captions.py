"""Subtitles, hook, watermark and outro as one ASS file. The panel draws its preview from the same groups."""

import itertools
import re
from collections.abc import Callable

from . import fonts
from .config import CaptionStyle, HookStyle, Profile

W, H = 1080, 1920
FONT = "Montserrat Black"
RISE = 46  # how far a line comes up in the "soft" and "panel" looks
HOOK_RISE = 140
PANEL = "#111111"  # behind the "panel" look
CAP_SIZE, HOOK_SIZE = 132, 124
CAP_CHARS, HOOK_CHARS = 14, 17  # capitals that fit across the frame at those sizes
CAM_H = 608  # webcam panel height: 1080 wide, 16:9
SUB_Y = {"cam": 1500, "blur": 1460, "fill": 1400}
HOOK_Y = {"cam": 790, "blur": 400, "fill": 400}
OUTRO_LEN = 2.7  # added after the clip over its frozen last frame, so the punchline stays visible
OUTRO_Y = 960
AVATAR = (175, 124)  # centre x and size of the avatar on the outro card
CLICK_SUBSCRIBE, SUBSCRIBED, CLICK_BELL = 0.90, 1.00, 1.75
TEXT = {
    "tr": ("Abone ol", "Abone olundu"), "en": ("Subscribe", "Subscribed"), "de": ("Abonnieren", "Abonniert"),
    "es": ("Suscribirse", "Suscrito"), "fr": ("S'abonner", "Abonné"), "pt": ("Inscrever-se", "Inscrito"),
    "ar": ("اشتراك", "مشترك"), "ru": ("Подписаться", "Вы подписаны"),
}

# "word*" also matches longer words that begin with it. The panel shows this list and can switch entries off
SWEARS = {
    "tr": ("hassiktir* hasiktir* assiktir* asiktir* hassıktır* hasıktır* orospu* amına* amina* ammına* ammina* amuna* amcık* amk "
           "aq sik* yarrak* yarrağ* yarak* göt götü götün göte götten götüne götünü götünden götünüz piç* oç pezevenk* kahpe* "
           "gavat* döl dölü dölün döle ibne* avrad*").split(),
    "en": ("fuck* motherfuck* shit* bitch* cunt* nigg* fagg* asshole* dick dicks dickhead pussy pussies").split(),
}
# people swear when something happens: in 8 streams this found moments that chat missed (docs/design.md)
HEATED = {"tr": ["lan", "ulan"], "en": ["damn*", "wtf", "omg", "holy", "hell"]}
INNOCENT = {"tr": ("sikke", "siklet", "siklon", "piçin")}  # begin like a swear word but are not

Word = dict  # {"text", "start", "end"}


def fold(text: str, language: str) -> str:
    if language == "tr":
        text = text.replace("I", "ı").replace("İ", "i")
    return text.lower()


def upper(text: str, language: str) -> str:
    if language == "tr":
        text = text.replace("i", "İ").replace("ı", "I")
    return text.upper()


def matcher(profile: Profile) -> Callable[[str], bool]:
    language = profile.language
    banned = [w for w in SWEARS.get(language, ()) if w not in profile.censor_allowed]
    banned += [fold(w.strip(), language) for w in profile.censor_words]
    exact = {w for w in banned if w and not w.endswith("*")}
    starts = tuple(w[:-1] for w in banned if len(w) > 1 and w.endswith("*"))
    innocent = INNOCENT.get(language, ())

    def hit(word: str) -> bool:
        bare = fold(word.strip(".,!?…'\"’"), language)
        forms = (bare, re.sub(r"(.)\1{2,}", r"\1", bare))  # "amkkkk"
        if re.search(r"[^\W\d]\*", bare):  # Whisper masked it by itself
            return True
        return any(f in exact or f.startswith(starts) for f in forms) and not bare.startswith(innocent) if bare else False

    return hit


def censor(words: list[Word], profile: Profile, on: bool | None = None) -> tuple[list[Word], list[Word]]:
    """Mask swear words as o**** and return the words to bleep. `on` is the clip's own switch; a word's own
    "censor" value beats the lists."""
    if not (profile.censor if on is None else on):
        return words, []
    hit = matcher(profile)
    out, bleeped = [], []
    for w in words:
        parts = w["text"].split(" ")  # Whisper sometimes glues two words together
        own = w.get("censor")
        hits = [bool(p) and (hit(p) if own is None else own) for p in parts]
        if any(hits):
            text = " ".join(re.sub(r"(?<=\w)\w", "*", p) if h else p for p, h in zip(parts, hits, strict=True))
            out.append({**w, "text": text})
            bleeped.append(w)
        else:
            out.append(w)
    return out, bleeped


# ---------- what is left of the cut ----------
def kept_parts(edit: dict) -> list[tuple[float, float]]:
    """The stretches of the source that stay, without the parts cut out of the middle."""
    at, end, out = edit["start"], edit["end"], []
    for a, b in sorted(edit.get("cuts") or []):
        if min(a, end) - at > 0.05:
            out.append((at, min(a, end)))
        at = max(at, b)
    return [*out, (at, end)] if end - at > 0.05 else out


def output_time(t: float, parts: list[tuple[float, float]]) -> float:
    """Where a second of the source ends up in the finished clip."""
    passed = 0.0
    for a, b in parts:
        if t <= b:
            return passed + max(0.0, t - a)
        passed += b - a
    return passed


def group_words(words: list[Word], max_words: int = 3, chars: int = CAP_CHARS, pause: float = 0.5) -> list[list[Word]]:
    groups, cur = [], []
    for w in words:
        wide = len(" ".join(x["text"] for x in [*cur, w])) > chars
        if cur and (len(cur) == max_words or wide or w["start"] - cur[-1]["end"] > pause):
            groups.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?,]$", w["text"]):
            groups.append(cur)
            cur = []
    return [*groups, cur] if cur else groups


def fit(text: str, size: int, chars: int) -> int:
    """Font size at which a long line still fits the frame."""
    return size if len(text) <= chars else size * chars // len(text)


def style_of(edit: dict, profile: Profile) -> CaptionStyle:
    return CaptionStyle(**edit["style"]) if edit.get("style") else profile.style


def opening_of(edit: dict, profile: Profile) -> HookStyle | None:
    """How the opening text looks and sounds in this clip. None: there is no text, or it is switched off."""
    if not edit["hook"].strip() or not edit.get("hook_on", True):
        return None
    return HookStyle(**edit["hook_style"]) if edit.get("hook_style") else profile.hook


def captions(edit: dict, profile: Profile) -> list[dict]:
    """What appears on screen, in seconds of the source: groups of words with the time each group stays."""
    style, parts = style_of(edit, profile), kept_parts(edit)
    words = [w for w in edit["words"] if any(a < (w["start"] + w["end"]) / 2 < b for a, b in parts)]
    shown, _ = censor(words, profile, edit.get("censor"))
    size, chars = round(CAP_SIZE * style.size), int(CAP_CHARS / style.size / fonts.get(style.font)["wide"])
    if style.shift:
        first = edit["start"]
        shown = [{**w, "start": max(first, w["start"] + style.shift), "end": max(first + 0.05, w["end"] + style.shift)}
                 for w in shown]
    groups = group_words(shown, style.words, chars)
    out = []
    for g, following in itertools.zip_longest(groups, groups[1:]):
        end = g[-1]["end"] + style.hold
        items = [{**w, "text": upper(w["text"], profile.language) if style.capitals else w["text"]} for w in g]
        out.append({"start": g[0]["start"], "end": min(end, following[0]["start"]) if following else end, "words": items,
                    "size": fit(" ".join(w["text"] for w in items), size, chars)})
    return out


# ---------- ASS ----------
def escape(text: str) -> str:
    return re.sub(r"[\r\n]+", " ", text).replace("\\", "").replace("{", "(").replace("}", ")")


def stamp(sec: float) -> str:
    cs = max(0, round(sec * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def bgr(colour: str) -> str:
    return f"{colour[5:7]}{colour[3:5]}{colour[1:3]}".upper()


def ink_on(colour: str) -> str:
    """Black or white, whichever reads better on the colour."""
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b))
    return "#111111" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 else "#FFFFFF"


def head(accent: str, style: CaptionStyle) -> str:
    font, border = fonts.get(style.font)["face"], bgr(style.outline_colour)
    text, colour = bgr(style.text), style.colour or accent
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT},{CAP_SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,6,0,5,40,40,0,1
Style: Say,{font},{CAP_SIZE},&H00{text},&H00FFFFFF,&H00{border},&H00000000,0,0,0,0,100,100,0,0,1,{style.outline},0,5,40,40,0,1
Style: Panel,{font},{CAP_SIZE},&H00{text},&H00FFFFFF,&H00{bgr(PANEL)},&H00000000,0,0,0,0,100,100,0,0,3,18,0,5,40,40,0,1
Style: Box,{font},{CAP_SIZE},&H00{bgr(ink_on(colour))},&H00FFFFFF,&H00{bgr(colour)},&H00000000,0,0,0,0,100,100,0,0,3,10,0,5,40,40,0,1
Style: Hook,{FONT},{HOOK_SIZE},&H00{bgr(ink_on(accent))},&H00FFFFFF,&H00{bgr(accent)},&H00000000,0,0,0,0,100,100,0,0,3,20,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""  # noqa: E501


def event(layer: int, start: float, end: float, tags: str, text: str, style: str = "Cap") -> str:
    return f"Dialogue: {layer},{stamp(start)},{stamp(end)},{style},,0,0,0,,{{{tags}}}{text}\n"


def rounded(w: int, h: int, r: int) -> str:
    k = round(0.5523 * r, 1)
    return (f"m {r} 0 l {w - r} 0 b {w - r + k} 0 {w} {r - k} {w} {r} l {w} {h - r} b {w} {h - r + k} {w - r + k} {h} "
            f"{w - r} {h} l {r} {h} b {r - k} {h} 0 {h - r + k} 0 {h - r} l 0 {r} b 0 {r - k} {r - k} 0 {r} 0")


BELL = "m 17 0 b 9 0 5 6 5 14 b 5 24 2 27 0 30 l 34 30 b 32 27 29 24 29 14 b 29 6 25 0 17 0 m 12 34 b 13 39 21 39 22 34"
CURSOR = "m 0 0 l 0 52 l 13 40 l 22 60 l 31 56 l 22 37 l 40 37 l 0 0"
COVER = f"m 0 0 l {W} 0 {W} {H} 0 {H}"


def initials(name: str) -> str:
    return "".join(w[0] for w in name.split()[:2]) or "?"


def outro(at: float, profile: Profile, avatar: bool) -> list[str]:
    """Channel card with a subscribe button: a cursor clicks it, then the bell, which rings."""
    y, end = OUTRO_Y, at + OUTRO_LEN
    ask, done = TEXT[profile.language]
    plain = r"\bord0\shad0\blur0"
    accent = bgr(profile.accent)
    name = profile.name or profile.handle or "ClipChaser"

    def rise(x, yy, fade=200):  # the parts of the card come up together
        return rf"\move({x},{yy + 50},{x},{yy},0,200)\fad(180,{fade})"

    def press(ms):
        return rf"\t({ms - 80},{ms},\fscx90\fscy90)\t({ms},{ms + 90},\fscx100\fscy100)"

    c1, c2 = int(CLICK_SUBSCRIBE * 1000), int(CLICK_BELL * 1000)
    ax, asize = AVATAR
    bx = 850
    ask_size, done_size = fit(ask, 34, 11), fit(done, 32, 12)
    bell_x = bx - 112
    out = [
        event(4, at, end, rf"\an7\pos(0,0)\p1\1c&H000000&\alpha&HFF&{plain}\t(0,250,\alpha&H60&)", COVER),
        event(5, at, end, rf"\an5\p1\1c&H0F0F0F&\1a&H10&{plain}{rise(W // 2, y)}", rounded(920, 200, 36)),
        event(7, at, end, rf"\an4\fs{fit(name, 42, 15)}{plain}{rise(262, y - 24 if profile.handle else y)}", escape(name)),
        event(8, at, at + SUBSCRIBED, rf"\an5\p1\1c&HFFFFFF&{plain}{rise(bx, y, 0)}{press(c1)}", rounded(270, 84, 42)),
        event(9, at, at + SUBSCRIBED, rf"\an5\fs{ask_size}\1c&H0F0F0F&{plain}{rise(bx, y, 0)}{press(c1)}", ask),
        event(8, at + SUBSCRIBED, end, rf"\an5\p1\1c&H3A3A3A&{plain}\pos({bx},{y})\fad(0,200)", rounded(300, 84, 42)),
        event(9, at + SUBSCRIBED, end, rf"\an4\fs{done_size}{plain}\pos({bell_x + 28},{y})\fad(0,200)", done),
        event(9, at + SUBSCRIBED, end, rf"\an5\p1{plain}\pos({bell_x},{y})\org({bell_x},{y - 20})\fad(0,200)"
              + "".join(rf"\t({t},{t + 90},\frz{a})" for t, a in
                        zip(range(800, 1250, 90), (22, -18, 12, -6, 0), strict=False)), BELL),
    ]
    if profile.handle:
        handle = "@" + profile.handle.lstrip("@")
        out.append(event(7, at, end, rf"\an4\fs{fit(handle, 28, 22)}\1c&HAAAAAA&{plain}{rise(262, y + 28)}", escape(handle)))
    if not avatar:
        out += [event(6, at, end, rf"\an5\p1\1c&H{accent}&{plain}{rise(ax, y)}", rounded(asize, asize, asize // 2)),
                event(7, at, end, rf"\an5\fs44\1c&H{bgr(ink_on(profile.accent))}&{plain}{rise(ax, y)}",
                      escape(upper(initials(name), profile.language)))]
    if profile.outro_text:
        line = upper(profile.outro_text, profile.language)
        out.append(event(7, at + 0.25, end, rf"\an5\fs{fit(line, 54, 24)}{rise(W // 2, y + 175)}", escape(line)))
    cursor = r"\an7\p1\1c&HFFFFFF&\3c&H000000&\bord3\shad2\4a&H80&\blur0.6"
    bell = (bell_x + 6, y + 10)
    return [
        *out,
        event(10, at + 0.30, at + 0.85, rf"{cursor}\move(990,1400,{bx + 10},{y + 12},0,500)\fad(120,0)", CURSOR),
        event(10, at + 0.85, at + 1.35, rf"{cursor}\pos({bx + 10},{y + 12}){press(c1 - 850)}", CURSOR),
        event(10, at + 1.35, at + 1.70, rf"{cursor}\move({bx + 10},{y + 12},{bell[0]},{bell[1]},0,300)", CURSOR),
        event(10, at + 1.70, end, rf"{cursor}\pos({bell[0]},{bell[1]})\fad(0,200){press(c2 - 1700)}", CURSOR),
    ]


def hook_lines(hook: str, language: str) -> list[str]:
    return [upper(line.strip(), language) for line in hook.split("\n") if line.strip()][:2]


def tint(at: float, last: float, before: str, now: str, pace: float) -> str:
    """Tags that ease a word into its spoken look and back when the next word begins. Times in ms."""
    return rf"{before}\t({at},{at + round(80 * pace)},{now})\t({last},{last + round(120 * pace)},{before})"


def zoom(percent: float, strength: float = 1) -> str:
    size = round(100 + (percent - 100) * strength)
    return rf"\fscx{size}\fscy{size}"


def moving(style: CaptionStyle, words: list[Word], at: list[int], colour: str, language: str) -> tuple[str, str, list[str]]:
    """One caption as (tags of the line, tags every word begins with, the words). `at`: when each word begins and the
    line ends, in ms. web/src/lib/stage.ts draws the same movement in the preview."""
    look, text, pace = style.look, bgr(style.text), style.pace
    white, spot = rf"\1c&H{text}&", rf"\1c&H{colour}&"
    said = [escape(w["text"]) for w in words]
    spans = list(itertools.pairwise(at))
    if look in ("soft", "panel"):  # a fading panel would show where the boxes of its words overlap
        fade = rf"\fad({round(150 * pace)},{round(120 * pace)})" if look == "soft" else ""
        return fade, "", [f"{{{tint(a, b, white, spot, pace)}}}{w}" for w, (a, b) in zip(said, spans, strict=True)]
    if look == "line":
        big, normal = zoom(114, style.strength), zoom(100)
        return "", "", [f"{{{tint(a, b, white + normal, spot + big, pace)}}}{w}" for w, (a, b) in zip(said, spans, strict=True)]
    if look == "slam":
        down, still = round(110 * pace), round(180 * pace)
        land = (rf"{zoom(170, style.strength)}\blur8\t(0,{down},{zoom(95, style.strength)}\blur0)"
                rf"\t({down},{still},{zoom(100)})")
        runs = [f"{{{tint(a, b, white, spot, pace)}}}{w}" for w, (a, b) in zip(said, spans, strict=True)]
        return rf"\fad({round(60 * pace)},0)", land, runs
    if look == "fill":  # karaoke: the colour runs through the word while it is said
        out = []
        for word, w, (a, b) in zip(words, said, spans, strict=True):
            stop = min(b, a + max(80, round((word["end"] - word["start"]) * 1000)))
            out.append(rf"{{\2c&H{text}&{spot}\kt{a // 10}\kf{max(1, stop // 10 - a // 10)}}}{w}")
        return "", "", out
    if look == "type":
        out = []
        for word, w, (a, b) in zip(words, said, spans, strict=True):
            step = type_step(word, a, b, pace)
            letters = [w] if language == "ar" else list(w)  # joined letters cannot be drawn one by one
            out.append("".join(rf"{{\alpha&HFF&\t({a + round(k * step)},{a + round(k * step) + 1},\alpha&H00&)}}{c}"
                               for k, c in enumerate(letters)))
        return "", "", out
    return "", "", [" ".join(said)]


def type_step(word: Word, start: int, following: int, pace: float = 1) -> float:
    """ms between two letters: typed while the word is said, and never slowly."""
    return min(60 * pace, 0.8 * min((word["end"] - word["start"]) * 1000, following - start) / max(1, len(word["text"])))


def spoken(edit: dict, profile: Profile, layout: str) -> list[str]:
    """The caption events."""
    style, parts = style_of(edit, profile), kept_parts(edit)
    look, colour, pace = style.look, bgr(style.colour or profile.accent), style.pace
    fast, slow, rise = round(70 * pace), round(150 * pace), round(RISE * style.strength)
    x, y = W // 2, style.y or SUB_Y[layout]
    out = []
    for group in captions(edit, profile):
        items, size = group["words"], rf"\fs{group['size']}"
        starts = [output_time(w["start"], parts) for w in items]
        end = output_time(group["end"], parts)
        at = [round((t - starts[0]) * 1000) for t in (*starts, end)]
        place = rf"\pos({x},{y}){size}"
        if look in ("pop", "box"):
            small, big, before = (70, 112, rf"\1c&H{colour}&\blur1") if look == "pop" else (80, 106, rf"\rBox{size}")
            grow = (rf"{before}{zoom(small, style.strength)}\t(0,{fast},{zoom(big, style.strength)})"
                    rf"\t({fast},{slow},{zoom(100)})")
            # one event for every word, because the line changes when the next word is said
            for i, start in enumerate(starts):
                line = []
                for j, w in enumerate(items):  # "pop": words not said yet keep their space, so the line does not jump
                    tags = "" if j != i else grow
                    if j > i and look == "pop":
                        tags = r"\alpha&HFF&"
                    line.append(f"{{{tags}}}{escape(w['text'])}{{\\r{size}}}" if tags else escape(w["text"]))
                out.append(event(0, start, starts[i + 1] if i + 1 < len(items) else end, place, " ".join(line), "Say"))
            continue
        if look == "neon":
            glow, letters = [], []
            for w, a in zip(items, at, strict=False):
                on1, off, on2 = (a + round(ms * pace) for ms in (50, 90, 150))
                on = rf"\t({a},{on1},\3a&H00&)\t({on1},{off},\3a&H90&)\t({off},{on2},\3a&H00&)"
                glow.append(rf"{{\r{size}\1a&HFF&\3c&H{colour}&\bord12\blur12\3a&HFF&{on}}}{escape(w['text'])}")
                letters.append(rf"{{\r{size}\bord{style.outline / 2:g}\alpha&H90&\t({a},{on2},\alpha&H00&)}}{escape(w['text'])}")
            out += [event(0, starts[0], end, place, " ".join(run), "Say") for run in (glow, letters)]
            continue
        line_tags, shared, runs = moving(style, items, at, colour, profile.language)
        if look in ("soft", "panel"):
            place = rf"\move({x},{y + rise},{x},{y},0,{round(180 * pace)}){size}"
        again = rf"{{\r{size}{shared}}}"
        out.append(event(0, starts[0], end, place + line_tags, f"{again} ".join(again + run for run in runs),
                         "Panel" if look == "panel" else "Say"))
    return out


def entrance(style: HookStyle, x: int, y: int) -> str:
    """How the opening text comes and goes. web/src/lib/stage.ts does the same."""
    up, still = round(120 * style.pace), round(220 * style.pace)
    return {
        "pop": rf"\pos({x},{y})\fad(0,220){zoom(40)}\t(0,{up},{zoom(112)})\t({up},{still},{zoom(100)})",
        "slide": rf"\move({x},{y + HOOK_RISE},{x},{y},0,{still})\fad({up},220)",
        "fade": rf"\pos({x},{y})\fad({still},220)",
        "none": rf"\pos({x},{y})",
    }[style.enter]


def build_ass(edit: dict, profile: Profile, layout: str, avatar: bool = False) -> str:
    length = sum(b - a for a, b in kept_parts(edit))
    out = [head(profile.accent, style_of(edit, profile))]
    if profile.watermark and profile.name:
        out.append(event(1, 0, length, rf"\an5\pos({W // 2},1610)\fs48\bord2\shad0\1a&H70&\3a&HA0&", escape(profile.name)))
    if opening := opening_of(edit, profile):
        lines = hook_lines(edit["hook"], profile.language)
        font = fonts.get(opening.font)
        chars = int(HOOK_CHARS / opening.size / font["wide"])
        size = min(fit(line, round(HOOK_SIZE * opening.size), chars) for line in lines)
        colour = opening.colour or profile.accent
        paint = (rf"\1c&H{bgr(ink_on(colour))}&\3c&H{bgr(colour)}&" if opening.look == "box" else rf"\1c&H{bgr(colour)}&")
        if opening.flash:
            out.append(event(3, 0, 0.2, r"\an7\pos(0,0)\bord0\shad0\p1\1c&HFFFFFF&\alpha&H50&\t(0,160,\alpha&HFF&)", COVER))
        out.append(event(2, 0, min(opening.seconds, length),
                         rf"\fn{font['face']}\fs{size}{paint}{entrance(opening, W // 2, opening.y or HOOK_Y[layout])}",
                         r"\N".join(escape(line) for line in lines), "Hook" if opening.look == "box" else "Cap"))
    if edit["captions"]:
        out += spoken(edit, profile, layout)
    if profile.outro:
        out += outro(length, profile, avatar)
    return "".join(out)
