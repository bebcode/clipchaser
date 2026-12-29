"""What a person would have to look for in a clip, so that they need not watch every one.

A stream is heard twice: once as a whole, to find moments (speech.listen), and once clip by clip, for the captions. Where the
two disagree one of them is wrong. Neither can be trusted alone, and a word that both miss stays missed (docs/design.md)."""

import json
import unicodedata
from collections.abc import Callable
from difflib import SequenceMatcher
from pathlib import Path

from .captions import fold, kept_parts, matcher
from .config import Profile
from .moments import AUDIENCE, LAUGHS
from .speech import PART, unlooped

AGREE = 0.7  # captions less like the second hearing than this are not to be trusted
HOLE, UNHEARD = 2.0, 3  # seconds without captions, and the words heard in it that make it a gap
NEAR = 2.5  # seconds: the second hearing only knows roughly when a word was said
SOUNDS_LIKE = 0.5  # "götürüş" and "götünü": the same sound, understood in two ways

Word = dict


def second_hearing(path: Path, language: str, first: float, last: float) -> list[Word] | None:
    """What was heard between two seconds of the stream. None: not all of it was listened to."""
    heard: dict[int, list[Word]] = {}
    if path.exists():
        for line in path.read_text("utf-8").splitlines():
            try:
                saved, start, words = json.loads(line)
            except ValueError:  # the line being written when the app was killed
                continue
            if saved == language:
                heard[start] = words
    parts = range(int(first // PART) * PART, max(int(first) + 1, int(last) - 1), PART)  # a clip may end a bit after the stream
    if any(p not in heard for p in parts):
        return None
    return [{**w, "start": round(w["start"] - first, 2), "end": round(w["end"] - first, 2)}
            for w in unlooped([w for p in parts for w in heard[p] if first <= middle(w) <= last])]


def middle(word: Word) -> float:
    return (word["start"] + word["end"]) / 2


def plain(word: Word, language: str) -> str:
    return "".join(c for c in fold(word["text"], language) if c.isalnum())


def told(words: list[Word], language: str) -> list[str]:
    """The words without punctuation, and a word said over and over only once: the two never agree on how often."""
    out: list[str] = []
    for w in words:
        if (text := plain(w, language)) and text not in out[-2:]:
            out.append(text)
    return out


def alike(a: list[Word], b: list[Word], language: str) -> float:
    return SequenceMatcher(None, "".join(told(a, language)), "".join(told(b, language)), autojunk=False).ratio()


def gaps(words: list[Word], heard: list[Word], start: float, end: float, language: str) -> list[tuple[float, float]]:
    """Stretches without captions in which the second hearing has words that are not written right beside them either."""
    out, at = [], start
    for a, b in [*((w["start"], w["end"]) for w in words if w["end"] > start and w["start"] < end), (end, end)]:
        if a - at >= HOLE:
            beside = {plain(w, language) for w in words if at - 2 * NEAR < middle(w) < a + 2 * NEAR}
            lost = [w for w in heard if at <= middle(w) <= a and plain(w, language) not in beside]
            if len(told(lost, language)) >= UNHEARD:
                out.append((round(at, 2), round(a, 2)))
        at = max(at, b)
    return out


def is_name(words: list[Word], i: int) -> bool:
    """A capital letter inside a sentence."""
    return words[i]["text"][:1].isupper() and i > 0 and not words[i - 1]["text"].endswith((".", "!", "?", "…"))


def missed_swears(words: list[Word], heard: list[Word], swears: Callable[[str], bool],
                  language: str) -> list[tuple[float, int | None]]:
    """Swear words that only the second hearing has, so nothing is bleeped there: the second of each, and which caption was
    written in its place, if one sounds like it. The two are laid side by side by their words, because the times of the
    second hearing are too rough for that."""
    ours, theirs = [plain(w, language) for w in words], [plain(w, language) for w in heard]
    settled = [w.get("censor") is not None or any(swears(p) for p in w["text"].split()) for w in words]
    out: list[tuple[float, int | None]] = []
    for kind, a, b, c, d in SequenceMatcher(None, ours, theirs, autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        for j in range(c, d):
            around = range(max(0, a - 1), min(len(words), b + 1))  # "amına koyayım" is one word in the other hearing
            if not swears(heard[j]["text"]) or any(settled[i] for i in around):
                continue
            close = [(SequenceMatcher(None, ours[i], theirs[j]).ratio(), i) for i in range(a, b)]
            like, i = max(close, default=(0, None))
            if like < SOUNDS_LIKE:
                out.append((round(middle(heard[j]), 1), None))
            elif not (is_name(words, i) and is_name(heard, j)):  # both wrote a name: "Patrick Pich"
                out.append((round(middle(words[i]), 1), i))
    return out


def bleep_missed(words: list[Word], heard: list[Word], profile: Profile) -> list[Word]:
    """Bleep the captions that the second hearing understood as a swear word. One bleep too many does no harm."""
    wrong = {i for _, i in missed_swears(words, heard, matcher(profile), profile.language) if i is not None}
    return [{**w, "censor": True} if i in wrong else w for i, w in enumerate(words)]


def strange(words: list[Word], language: str) -> bool:
    """Letters of another alphabet: Whisper guesses when it does not understand."""
    if language in ("ar", "ru"):
        return False
    return any(c.isalpha() and "LATIN" not in unicodedata.name(c, "LATIN") for w in words for c in w["text"])


def has_chat(stream: dict) -> bool:
    return stream["platform"] != "file"


def problems(clip: dict, profile: Profile, chat: bool) -> list[dict]:
    """What is wrong with a clip, as {"kind", "at": seconds of its footage}. Empty: nothing was found.
    `chat`: whether the stream has one."""
    edit, heard, language = clip["edit"], clip.get("second"), profile.language
    parts = kept_parts(edit)

    def kept(at: float) -> bool:
        return any(a <= at <= b for a, b in parts)

    out: list[dict] = []

    def add(kind: str, at: list[float] = ()) -> None:
        out.append({"kind": kind, "at": list(at)})

    words = [w for w in edit["words"] if kept(middle(w))]
    if heard is None:
        if profile.auto:  # only says why the clip was not prepared by itself
            add("once")
    else:
        heard = [w for w in heard if kept(middle(w))]
        if (profile.censor if edit.get("censor") is None else edit["censor"]) and (
                at := [t for t, _ in missed_swears(words, heard, matcher(profile), language)]):
            add("swear", at)
        if edit["captions"]:
            holes = [a for a, b in gaps(edit["words"], heard, edit["start"], edit["end"], language) if kept((a + b) / 2)]
            if holes:
                add("gap", holes)
            if (words or heard) and alike(words, heard, language) < AGREE:
                add("unsure")
    if edit["captions"] and strange(words, language) and not any(p["kind"] == "unsure" for p in out):
        add("unsure")
    laughter = clip.get("laughter", 0)
    # where few people write one laugh is enough. A clip of an older version has no count and is judged as in a full chat
    amused = laughter >= LAUGHS or (laughter > 0 and clip.get("writers", AUDIENCE) < AUDIENCE)
    if chat and (clip["score"] is not None or clip.get("heard")) and not amused:
        add("quiet")  # a clip the streamer added is not judged
    out += [{"kind": kind, "at": []} for kind in ("foreign", "page", "dark") if clip.get(kind)]
    return out
