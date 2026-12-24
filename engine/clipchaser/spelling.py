"""The streamer's dictionary: words that Whisper hears wrong, put right after it has written them.

Giving Whisper the words beforehand (hotwords, initial_prompt) made the captions worse: docs/design.md."""

import re
from itertools import pairwise

from .captions import fold
from .config import Fix

PUNCTUATION = ".,!?…\"“”:;()"


def _bare(text: str, language: str) -> str:
    return fold(text.strip(PUNCTUATION), language).replace("’", "'")


def _close(a: str, b: str) -> bool:
    """One letter wrong, missing or too much, but never the first one."""
    if a[:1] != b[:1] or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b, strict=True)) <= 1
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def _name(text: str, names: list[str], language: str) -> str | None:
    """`text` with a name of the dictionary in it written right; the suffix after ' stays."""
    core = text.strip(PUNCTUATION)
    stem, mark, suffix = re.match(r"([^'’]*)(['’]?)(.*)", core).groups()
    # an ordinary word may look like a name, but Whisper gives names a capital letter
    for name in names:
        same = fold(stem, language) == fold(name, language)
        if same or (len(name) >= 5 and stem[:1].isupper() and name[:1].isupper()
                    and _close(fold(stem, language), fold(name, language))):
            return text.replace(core, name + mark + suffix, 1)
    return None


def correct(words: list[dict], fixes: list[Fix], language: str) -> list[dict]:
    """The words with every known mistake replaced. The times of the words stay."""
    pairs = sorted(((_bare(f.heard, language).split(), f.write.split()) for f in fixes if f.heard), key=lambda p: -len(p[0]))
    names = [f.write for f in fixes if not f.heard]
    out, i = [], 0
    while i < len(words):
        for heard, write in pairs:
            run = words[i:i + len(heard)]
            if heard and [_bare(w["text"], language) for w in run] == heard:
                start, end = run[0]["start"], run[-1]["end"]
                tail = re.search(rf"[{re.escape(PUNCTUATION)}]*$", run[-1]["text"]).group()
                if len(write) == len(run):
                    times = [(w["start"], w["end"]) for w in run]
                else:
                    step = (end - start) / len(write)
                    times = list(pairwise(round(start + k * step, 3) for k in range(len(write) + 1)))
                out += [{**run[min(k, len(run) - 1)], "text": text + (tail if k == len(write) - 1 else ""), "start": a, "end": b}
                        for k, (text, (a, b)) in enumerate(zip(write, times, strict=True))]
                i += len(heard)
                break
        else:
            out.append({**words[i], "text": _name(words[i]["text"], names, language) or words[i]["text"]})
            i += 1
    return out
