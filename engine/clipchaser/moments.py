"""Find the moments worth clipping: chat density for streams, loudness for local files."""

import bisect
import functools
import itertools
import json
import re
import statistics
import subprocess
from array import array
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .captions import HEATED, matcher
from .config import Profile
from .media import FFMPEG, NO_WINDOW, Context, MediaError
from .sources import PAGES, Message, Page, Vod

MIN_LEN, MAX_LEN = 35, 57  # a bit under a minute: longer Shorts are blocked more easily
WIN, LONG_WIN = 10, 40  # a sharp spike (a fail, a joke) and sustained hype (a story, a reveal)
TAIL = 12  # seconds kept after the spike: chat laughs before the scene is over
LEAD, LONG_LEAD = 25, 10  # seconds kept before the reaction: stream delay and build-up
GAP = 90  # minimum seconds between two moments
MIN_CHATTERS = (5, 3)  # small channels: what five people did not fill may be three; fewer is never a moment
SKIP_START = 900  # streams open with a waiting screen and greeting spam
STEP = 15  # seconds between chat samples; 20 already loses moments (docs/design.md)
MAX_ROUNDS = 12
TALK_LEN, TALK_MIN = 45, 3  # a moment found in the speech, and the heated words it needs
WORKERS = 4
PART = 120  # samples, half an hour of chat: read in parts, so the first clips do not wait for the whole stream
UNSETTLED = 300  # the newest seconds read: what follows can still change how a moment there compares

GREETINGS = set("sa as selam selamlar slm sea selamünaleyküm selamunaleykum aleykümselam aleykumselam merhaba mrb hg "
                "hoşgeldin hoşgeldiniz hosgeldin hoş geldin geldiniz günaydın iyi akşamlar aç ac abi kanka hi hello hey "
                "yo sup".split())
# letters are squeezed ("selaaam" -> "selam") before the lookup, so the list is squeezed the same way
GREETINGS = {re.sub(r"(.)\1+", r"\1", w) for w in GREETINGS}
GREETING_EMOTE = re.compile(r"\[emote:\d+:[^\]]*(SA|wave|hi|hello)\]", re.I)
EMOTE = re.compile(r"\[emote:\d+:([^\]]*)\]")
LAUGH_EMOTE = re.compile(r"kek(?!bye)|haha|lul|lol|lmao|xd|icant|laugh|gagaga", re.I)  # also in "[emote:1:channelxd]"
LAUGH_WORD = re.compile(r"h+[aeıiu]+h+[aeıiu]+|^x+d+$|^lo+l$|^lmf?ao|^kekw+$|jaja|^rofl")
LAUGH_ICON = re.compile("[😂🤣😹💀😆]")
MASH = re.compile(r"asdf|sdfg|fghj|(?:sj|js|ks|sk|kd|dk|sh|hs){2,}")  # keyboard rows and "sjsj", "ksks"
CONSONANTS = re.compile(r"[bcçdfgğhjklmnpqrsştvwxyz]+")
LAUGHS = 0.3  # share of the chatters who laughed; below it chat was busy with something else
AUDIENCE = 8  # people who write; fewer say nothing about how funny a moment is
CROWD, CROWD_TIME = 6, 30  # people who write the same single word within these seconds: a giveaway or a request


@functools.lru_cache(100_000)  # the same messages are counted again after every page read closely
def is_greeting(text: str) -> bool:
    if GREETING_EMOTE.search(text):
        return True
    words = EMOTE.sub(" ", text).replace("I", "ı").replace("İ", "i").lower()
    words = [re.sub(r"(.)\1+", r"\1", w) for w in re.findall(r"\w+", words)]
    return bool(words) and all(w in GREETINGS for w in words)


def _lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def is_mash(word: str) -> bool:
    """Letters hit at random, "sjdkfjs". Stretched words ("offff") are squeezed first, so they do not count."""
    word = re.sub(r"(.)\1+", r"\1", word)
    if len(word) < 5 or not word.isalpha():
        return False
    runs = [len(r) for r in CONSONANTS.findall(word)]
    longest = max(runs, default=0)
    return bool(MASH.search(word)) or longest >= 5 or (len(word) >= 8 and longest >= 4 and sum(runs) / len(word) >= 0.75)


@functools.lru_cache(100_000)
def laughs(text: str) -> bool:
    if LAUGH_ICON.search(text) or any(LAUGH_EMOTE.search(e) for e in EMOTE.findall(text)):
        return True
    plain = re.sub(r"https?://\S+|@\S+", " ", _lower(EMOTE.sub(" ", text)))
    return any(LAUGH_WORD.search(w) or is_mash(w) for w in re.findall(r"[^\W\d_]+", plain))


def reactions(messages: list[Message]) -> list[Message]:
    """Chat without commands and without the one word that a crowd writes at once: giveaways are not funny."""
    said: dict[str, list[Message]] = {}
    for m in messages:
        word = _lower(m[2]).strip()
        if word and " " not in word and not laughs(m[2]):
            said.setdefault(word, []).append(m)
    crowd = set()
    for same in said.values():
        same.sort(key=lambda m: m[0])
        first = 0
        for last in range(len(same)):
            while same[last][0] - same[first][0] > CROWD_TIME:
                first += 1
            if last - first + 1 >= CROWD and len({m[1] for m in same[first:last + 1]}) >= CROWD:
                crowd.update(same[first:last + 1])
    return [m for m in messages if not m[2].startswith("!") and m not in crowd]


def find_moments(counts: list[float], n: int, taken: list[tuple[int, int]] = ()) -> list[tuple[int, int, float]]:
    """(start, end, score) sorted by time. counts: active chatters per second."""
    length = len(counts)
    acc = [0, *itertools.accumulate(counts)]
    skip = min(SKIP_START, length // 10)
    gap = min(GAP, max(MAX_LEN, length // 3))  # a video of a few minutes has room for more than one, too

    def window(win):
        w = [acc[min(i + win, length)] - acc[i] for i in range(length)]
        # a local baseline keeps a busy late stream from drowning the early part
        base = {i // 30: statistics.median(w[max(0, i - 300):i + 300]) for i in range(0, length, 30)}
        return w, [w[i] / (base[i // 30] + 3 * win / WIN) for i in range(length)]

    windows = [window(WIN), window(LONG_WIN)]

    def clip(i, kind):
        score = windows[kind][1]
        if kind == 0:
            hot = 0  # how long chat stays hot after the spike
            while i + WIN + hot < length and hot < MAX_LEN and score[i + WIN + hot] >= score[i] * 0.5:
                hot += 1
            start, tail = max(0, i - LEAD), WIN + hot + TAIL
        else:
            start, tail = max(0, i - LONG_LEAD), LONG_WIN + 5
        return start, min(length, start + min(MAX_LEN, max(MIN_LEN, i - start + tail)))

    def is_free(i, kind):
        start, end = clip(i, kind)
        return not any(a < end and start < b for a, b in taken)

    # sustained scores are naturally lower, so the two rankings take turns instead of competing
    order = [sorted(range(skip, length), key=score.__getitem__, reverse=True) for _, score in windows]
    picked: list[tuple[int, int]] = []
    for chatters in MIN_CHATTERS:
        ranks = [iter(o) for o in order]
        done = [False, False]
        for kind in itertools.cycle((0, 1)):
            if len(picked) >= n or all(done):
                break
            for i in ranks[kind]:
                if (windows[kind][0][i] >= chatters and all(abs(i - p) >= gap for p, _ in picked)
                        and is_free(i, kind)):
                    picked.append((i, kind))
                    break
            else:
                done[kind] = True

    return [(*clip(i, kind), round(windows[kind][1][i], 2)) for i, kind in sorted(picked)]


def find_talk(words: list[dict], n: int, language: str, taken: list[tuple[int, int]] = (),
              messages: list[Message] = ()) -> list[tuple[int, int]]:
    """(start, end) of the stretches with the most heated words, sorted by time. `words`: what is said in the stream.
    `messages`: its chat. Where enough people write and hardly any of them laughs, the words were only an argument.
    Where few people write, heated words alone say little: more stretches are looked at and the ones somebody laughed at
    come first."""
    heated = matcher(Profile(language=language, censor_words=HEATED.get(language, [])))
    times = sorted(w["start"] for w in words if heated(w["text"]))
    scored = []
    for start in range(0, int(times[-1]) + 1 if times else 0, 5):
        hot = bisect.bisect_left(times, start + TALK_LEN) - bisect.bisect_left(times, start)
        if hot >= TALK_MIN and start >= SKIP_START:
            scored.append((-hot, start))
    picked: list[int] = []
    boring: list[int] = []  # not tried again a few seconds further on
    for _, start in sorted(scored):
        if len(picked) >= pool(n):
            break
        if (all(abs(start - p) >= GAP for p in picked) and all(abs(start - p) >= TALK_LEN for p in boring)
                and not any(start < b and a < start + TALK_LEN for a, b in taken)):
            (boring if ignored(messages, start, start + TALK_LEN) else picked).append(start)
    crowded = sum(writers(messages, p, p + TALK_LEN) >= AUDIENCE for p in picked)
    if crowded < len(picked) / 2:
        said = reactions(messages)
        picked.sort(key=lambda p: laughter(said, p, p + TALK_LEN), reverse=True)  # equal ones stay in order of heat
    return [(p, p + TALK_LEN) for p in sorted(picked[:n])]


def settle(start: float, end: float, words: list[dict], length: float) -> tuple[float, float]:
    """Move the ends of a clip to where a sentence begins and stops, when that is close."""
    breaks = []  # (last word ends, next word starts)
    for a, b in itertools.pairwise([{"text": "", "start": 0, "end": 0}, *words, {"text": "", "start": length, "end": length}]):
        gap = b["start"] - a["end"]
        if gap >= 0.6 or (gap >= 0.1 and a["text"].endswith((".", "!", "?", "…"))):
            breaks.append((a["end"], b["start"]))
    starts = [max(b - 0.2, (a + b) / 2) for a, b in breaks]  # never inside the word before
    near = [t for t in starts if start - 4 <= t <= start + 3 and (t >= start or end - t <= MAX_LEN)]
    begin = min(near, key=lambda t: abs(t - start), default=start)
    # later is better than earlier: the clip must not stop before the punchline
    stops = [min(a + 0.8, (a + b) / 2 if b - a < 1.6 else b) for a, b in breaks]
    silent = any(a + 0.8 <= end <= b for a, b in breaks)
    later = [t for t in stops if end <= t <= end + 10 and t - begin <= MAX_LEN]
    earlier = [t for t in stops if end - 8 <= t < end]
    stop = end if silent else min(later) if later else max(earlier, default=end)
    if stop - begin < MIN_LEN / 2:
        return start, end
    return round(max(0, begin), 1), round(min(length, stop), 1)


def talk_share(clips: list[dict]) -> float:
    """How much of a scan goes to moments found in the speech. Half, until the streamer's own decisions say more:
    what they keep counts for its source, what they call dull against it."""
    worth = {}
    for heard in (True, False):
        # clips added by hand say nothing about the scan
        mine = [c for c in clips if bool(c.get("heard")) == heard and (heard or c["score"] is not None)]
        kept, dull = sum(c["state"] == "kept" and not c.get("auto") for c in mine), sum(c.get("reason") == "dull" for c in mine)
        worth[heard] = (kept + 5) / (kept + dull + 10)  # +5 of 10: a few clicks must not swing it
    return min(0.7, max(0.3, worth[True] / (worth[True] + worth[False])))


def clip_count(length: float) -> int:
    """Two moments an hour, but enough to choose from after a short stream and not too many to watch after a long one."""
    return round(min(20, max(6, length / 1800)))


def _writing(messages: list[Message], start: float, end: float) -> dict[str, bool]:
    """Who wrote in this moment, and whether they laughed. Chat answers late, so it looks a bit later."""
    people: dict[str, bool] = {}
    for t, user, text in messages:
        if start + 15 <= t < end + 10 and not is_greeting(text):
            people[user] = people.get(user, False) or laughs(text)
    return people


def writers(messages: list[Message], start: float, end: float) -> int:
    return len(_writing(messages, start, end))


def laughter(messages: list[Message], start: float, end: float) -> float:
    """The share of the people writing in this moment who laughed."""
    people = _writing(messages, start, end)
    return sum(people.values()) / max(AUDIENCE, len(people))


def ignored(messages: list[Message], start: float, end: float) -> bool:
    """Chat was there and did not laugh."""
    return writers(messages, start, end) >= AUDIENCE and laughter(messages, start, end) < LAUGHS


def funniest(found: list[tuple[int, int, float]], messages: list[Message], n: int) -> list[tuple[int, int, float]]:
    """Chat is also busy during giveaways, greetings and goodbyes; laughing tells the moments apart (docs/design.md)."""
    messages = reactions(messages)
    best = sorted(found, key=lambda m: laughter(messages, m[0], m[1]), reverse=True)[:n]
    return sorted(best)


def pool(n: int) -> int:
    """How many busy moments to look at to choose n."""
    return 3 * n


def top_words(messages: list[Message], start: float, end: float, k: int = 4) -> list[str]:
    """Words people wrote in this moment more than in the rest of the stream."""
    here: dict[str, int] = {}
    everywhere: dict[str, int] = {}
    for t, _, text in messages:
        if is_greeting(text):
            continue
        for word in set(EMOTE.sub(r" \1 ", text).split()):
            if 1 < len(word) <= 24 and word[0] != "@":  # not the name of a viewer
                everywhere[word] = everywhere.get(word, 0) + 1
                if start <= t <= end + 15:
                    here[word] = here.get(word, 0) + 1
    # count x share of its uses that fall in this moment: a channel's all-day emote scores low
    ranked = sorted(here, key=lambda w: -here[w] * here[w] / everywhere[w])
    return [w for w in ranked if here[w] > 1][:k]


class ChatLog:
    """Chat pages saved one per line, so a stopped scan continues where it was."""

    def __init__(self, path: Path):
        self.path = path
        self.pages: dict[int, Page] = {}
        if path.exists():
            for line in path.read_text("utf-8").splitlines():
                try:
                    offset, messages, first, end = json.loads(line)
                except ValueError:  # the line being written when the app was killed
                    continue
                self.pages[offset] = ([tuple(m) for m in messages], first, end)

    def fetch(self, vod: Vod, offsets: list[int], ctx: Context, report: Callable[[float], None]) -> None:
        todo = [o for o in offsets if o not in self.pages]
        read, total = len(offsets) - len(todo), max(1, len(offsets))
        pool = ThreadPoolExecutor(WORKERS)
        try:
            with self.path.open("a", encoding="utf-8") as f:
                f.write("\n")  # ends a half-written line from a killed run
                jobs = {pool.submit(PAGES[vod.platform], vod, o, ctx): o for o in todo}
                for job in as_completed(jobs):
                    page = self.pages[jobs[job]] = job.result()
                    f.write(json.dumps([jobs[job], *page], ensure_ascii=False) + "\n")
                    f.flush()
                    read += 1
                    report(read / total)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

    def forget_people(self) -> None:
        """Once a scan is done the account numbers have served: a count per person is all that is needed."""
        numbers: dict[str, str] = {}
        for offset, (messages, first, end) in self.pages.items():
            self.pages[offset] = ([(t, numbers.setdefault(user, f"p{len(numbers)}"), text) for t, user, text in messages],
                                  first, end)
        part = self.path.with_suffix(".part")
        part.write_text("".join(json.dumps([o, *page], ensure_ascii=False) + "\n" for o, page in self.pages.items()), "utf-8")
        part.replace(self.path)

    def covered(self, length: int) -> list[bool]:
        out = [False] * length
        for _, first, end in self.pages.values():
            for s in range(first, min(end, length)):
                out[s] = True
        return out

    def counts(self, length: int) -> list[float]:
        """Active chatters per second. Unread gaps get the busier neighbour's density: an optimistic guess that
        scan_chat then checks, so a spike between two samples is not lost and a false one does not survive."""
        users: list[set[str]] = [set() for _ in range(length)]
        for messages, _, _ in self.pages.values():
            for t, user, text in messages:
                if 0 <= t < length and not is_greeting(text):
                    users[int(t)].add(user)
        out = [float(len(u)) for u in users]
        spans = sorted((first, end) for _, first, end in self.pages.values())
        edge, before = 0, 0.0
        for first, end in spans:
            first, end = min(first, length), min(end, length)
            density = sum(out[first:end]) / max(1, end - first)
            if first > edge:
                out[edge:first] = [max(before, density)] * (first - edge)
            if end > edge:
                edge, before = end, density
        out[edge:] = [before] * (length - edge)
        return out

    def curve(self, length: int) -> list[float]:
        """The hype curve so far: empty where nothing is read yet."""
        end = min(length, max((end for _, _, end in self.pages.values()), default=0))
        return buckets(self.counts(length)[:end] + [0.0] * (length - end))

    def messages(self) -> list[Message]:
        return sorted({m for messages, _, _ in self.pages.values() for m in messages})


def scan_chat(vod: Vod, log: ChatLog, n: int, ctx: Context, sampled: Callable[[], None] = lambda: None,
              early: Callable[[list[float], int, float], None] | None = None) -> list[float]:
    """Sample the whole chat, then read the candidates completely until the ranking no longer rests on guesses.
    While the rest is still being read, `early` gets the counts so far, the second they are settled up to, and how much
    of the stream that is."""
    length = vod.duration
    drawn = 0.0

    def sampling(done: float) -> None:
        nonlocal drawn
        ctx.progress(done * 0.85, "chat")
        if done - drawn > 0.04:
            drawn = done
            sampled()

    def so_far(end: int) -> list[float]:
        return log.counts(end) + [0.0] * (length - end)

    def read_closely(end: int, n: int, report: Callable[[float], None]) -> None:
        for turn in range(MAX_ROUNDS * 4):
            covered, need = log.covered(end), set()
            for a, b, _ in find_moments(so_far(end), pool(n)):
                seconds = range(min(b + 5, end - 1), a, -1) if backwards else range(a, min(b + 5, end))
                missing = next((s for s in seconds if not covered[s] and s not in log.pages), None)
                if missing is not None:
                    need.add(missing)
            if not need:
                break
            log.fetch(vod, sorted(need), ctx, lambda v: None)
            report(turn / (MAX_ROUNDS * 4))

    backwards = vod.platform == "kick"  # Kick pages end at their offset, Twitch pages start there
    samples = list(range(STEP, length, STEP))
    for at in range(0, len(samples), PART):
        part = samples[at:at + PART]
        log.fetch(vod, part, ctx, lambda v, at=at, part=part: sampling((at + v * len(part)) / len(samples)))
        end = part[-1]
        if early and at + PART < len(samples):
            read_closely(end, int(n * end / length), lambda v: None)
            early(so_far(end), end - UNSETTLED, end / length)
    sampled()
    read_closely(length, n, lambda v: ctx.progress(0.85 + 0.15 * v, "detail"))
    return log.counts(length)


def scan_loudness(path: Path, length: int, ctx: Context) -> list[float]:
    """A file has no chat: use how much louder each second is than the typical one."""
    import numpy as np

    rate = 8000
    proc = subprocess.Popen([FFMPEG, "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1",
                             "-ar", str(rate), "-f", "s16le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=NO_WINDOW)
    levels = array("d")
    try:
        while chunk := proc.stdout.read(rate * 2):
            pcm = np.frombuffer(chunk[:len(chunk) // 2 * 2], dtype=np.int16).astype(np.float64)
            levels.append(float(np.sqrt(np.mean(pcm**2))) if len(pcm) else 0.0)
            if len(levels) % 30 == 0:
                ctx.progress(len(levels) / max(1, length), "audio")
    finally:
        proc.kill()
        proc.wait()
    if not levels:
        raise MediaError("no_audio")
    typical = statistics.median(levels) or 1.0
    counts = [min(v / typical, 20.0) for v in levels][:length]
    return counts + [0.0] * (length - len(counts))


def buckets(counts: list[float], n: int = 480) -> list[float]:
    """The hype curve for the panel: the peak of each slice, so a short spike stays visible."""
    size = max(1, len(counts) / n)
    smooth = [sum(counts[max(0, i - 4):i + 5]) / 9 for i in range(len(counts))]
    return [round(max(smooth[int(i * size):max(int(i * size) + 1, int((i + 1) * size))]), 3)
            for i in range(min(n, len(counts)))]
