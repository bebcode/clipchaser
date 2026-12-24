"""Where streams come from: Kick, Twitch or a file on this computer."""

import datetime as dt
import json
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .media import Context

EMPTY_PAGE = 15  # seconds taken as silent when a page has no messages

Message = tuple[float, str, str]  # seconds from stream start, user id, text
Page = tuple[list[Message], int, int]  # messages, and the seconds [from, to) for which they are complete

KICK_VOD = re.compile(r"^(?:https?://)?(?:(?:www|m)\.)?kick\.com/([\w-]+)/videos/([0-9a-fA-F-]{36})/?(?:[?#].*)?$", re.I)
TWITCH_VOD = re.compile(r"^(?:https?://)?(?:(?:www|m)\.)?twitch\.tv/(?:[\w-]+/)?(?:videos|v)/(\d+)/?(?:[?#].*)?$", re.I)
CHANNEL = re.compile(r"^(?:https?://)?(?:(?:www|m)\.)?(kick\.com|twitch\.tv)/([\w-]+)(?:/videos)?/?(?:[?#].*)?$", re.I)
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
TWITCH_CLIENT = "kimne78kx3ncx6brgo4mv6wki5h1ko"  # the public id twitch.tv itself uses
TWITCH_COMMENTS = "b70a3591ff0f4e0313d126c6a1502d79a1c02baebb288227c582044aa76adf6a"


class SourceError(Exception):
    """A problem the user can act on. The message is a code; the panel has the text in each language."""


@dataclass
class Vod:
    platform: str
    url: str
    title: str
    channel: str
    channel_id: str
    started: float  # unix time
    duration: int
    media: str
    sound: str = ""  # the smallest version that has the sound


class Pace:
    """Shared request pace: a short burst, then a steady rate. Slows down for everyone after a 429."""

    def __init__(self, rate: float, burst: int):
        self.base = self.rate = rate
        self.burst = burst
        self.tokens = float(burst)
        self.at = time.monotonic()
        self.lock = threading.Lock()

    def wait(self, ctx: Context) -> None:
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.burst, self.tokens + (now - self.at) * self.rate)
            self.at = now
            self.tokens -= 1
            pause = -self.tokens / self.rate if self.tokens < 0 else 0
        ctx.stop.wait(pause)  # a cancelled task does not sit out its turn
        ctx.check()

    def slow(self, pause: float) -> None:
        with self.lock:
            self.rate = max(self.base / 4, self.rate * 0.9)
            self.tokens = min(self.tokens, -pause * self.rate)

    def ok(self) -> None:
        with self.lock:
            self.rate = min(self.base, self.rate * 1.002)


# measured 2026-12-23: Kick answers 429 above about 1.6 requests a second and drops all connections from an address
# that keeps pushing, so stay well below
kick_pace = Pace(1.2, 50)
twitch_pace = Pace(8, 20)


def request_json(url: str, pace: Pace, body: object = None, headers: dict | None = None, ctx: Context | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={**HEADERS, **(headers or {})})
    ctx = ctx or Context()
    dropped = 0
    for attempt in range(8):
        pace.wait(ctx)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                result = json.load(r)
            pace.ok()
            return result
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise SourceError("not_found") from None
            if e.code != 429 and e.code < 500:
                raise SourceError("refused") from None
            retry = e.headers.get("Retry-After") or ""
            pace.slow(max(int(retry) if retry.isdigit() else 0, 2 * (attempt + 1)))
        except (OSError, ValueError):
            dropped += 1
            if dropped == 4:  # offline, or the site is blocking this address: pushing on makes it worse
                break
            pace.slow(5 * dropped)
    raise SourceError("unreachable")


def iso_time(value: str) -> float:
    return dt.datetime.fromisoformat(value.replace("Z", "").replace(" ", "T")).replace(tzinfo=dt.UTC).timestamp()


# ---------- addresses ----------
def _kick_videos(slug: str) -> list[dict]:
    channel = request_json(f"https://kick.com/api/v2/channels/{slug}", kick_pace)
    data = request_json(f"https://web.kick.com/api/v1/channels/{channel['id']}/videos", kick_pace)
    return data.get("data") or []


def _kick_current_id(slug: str, uid: str) -> str:
    """Older links carry an id that playback no longer accepts: match the stream by its start time."""
    if uid[14] == "7":
        return uid
    old = request_json(f"https://kick.com/api/v2/channels/{slug}/videos", kick_pace)
    start = next((iso_time(v["start_time"]) for v in old if v["video"]["uuid"] == uid), None)
    if start is not None:
        for v in _kick_videos(slug):
            if abs(iso_time(v["start_time"]) - start) < 120:
                return v["id"]
    raise SourceError("expired")


def normalise(url: str) -> tuple[str, str]:
    """(platform, canonical url) of a stream link, or SourceError."""
    url = url.strip()
    if m := KICK_VOD.match(url):
        return "kick", f"https://kick.com/{m[1].lower()}/videos/{m[2].lower()}"
    if m := TWITCH_VOD.match(url):
        return "twitch", f"https://www.twitch.tv/videos/{m[1]}"
    raise SourceError("bad_link")


def pick_format(formats: list[dict]) -> str | None:
    """Best H.264 stream up to 1080p: the browser can play it and it is cut without re-encoding."""
    usable = [f for f in formats if f.get("url") and (f.get("height") or 0) <= 1080
              and (f.get("vcodec") or "").startswith("avc1") and f.get("acodec") != "none"]
    best = max(usable, key=lambda f: (f.get("height") or 0, f.get("fps") or 0, f.get("tbr") or 0), default=None)
    return best and best["url"]


def pick_sound(formats: list[dict]) -> str:
    """The smallest version with sound: listening to a whole stream needs no picture."""
    usable = [f for f in formats if f.get("url") and f.get("acodec") != "none"]
    best = min(usable, key=lambda f: f.get("tbr") or f.get("abr") or float("inf"), default=None)
    return best["url"] if best else ""


def resolve(url: str) -> Vod:
    import yt_dlp

    platform, url = normalise(url)
    slug = ""
    if platform == "kick":
        slug, uid = KICK_VOD.match(url).groups()
        url = f"https://kick.com/{slug}/videos/{_kick_current_id(slug, uid)}"
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noprogress": True, "logger": _Quiet()}) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        text = str(e)
        if "NOT_FOUND" in text or "does not exist" in text:
            raise SourceError("expired") from None
        if "subscri" in text.lower() or "login" in text.lower():
            raise SourceError("subscribers_only") from None
        raise SourceError("no_address") from e
    media = pick_format(info.get("formats") or [])
    if not media or not info.get("duration"):
        raise SourceError("not_playable")
    return Vod(platform, url, info.get("title") or url, info.get("uploader") or slug,
               str(info.get("channel_id") or ""), float(info.get("timestamp") or 0), int(info["duration"]), media,
               pick_sound(info["formats"]))


class _Quiet:
    def debug(self, _): ...
    def info(self, _): ...
    def warning(self, _): ...
    def error(self, _): ...


def channel_name(url: str) -> str:
    """Such as kick.com/name, or SourceError."""
    m = CHANNEL.match(url.strip())
    if not m:
        raise SourceError("bad_channel")
    return f"{m[1].lower()}/{m[2].lower()}"


def list_channel(url: str) -> list[dict]:
    site, slug = channel_name(url).split("/")
    if site == "kick.com":
        return [{"url": f"https://kick.com/{slug}/videos/{v['id']}", "title": v["title"], "started": iso_time(v["start_time"]),
                 "duration": v["duration"]} for v in _kick_videos(slug)
                if v.get("status") == "public" and not v.get("is_live")]
    query = ("query($login:String!){user(login:$login){videos(first:20,type:ARCHIVE,sort:TIME)"
             "{edges{node{id title lengthSeconds createdAt}}}}}")
    data = _twitch({"query": query, "variables": {"login": slug}})
    user = (data.get("data") or {}).get("user")
    if not user:
        raise SourceError("channel_not_found")
    return [{"url": f"https://www.twitch.tv/videos/{n['id']}", "title": n["title"], "started": iso_time(n["createdAt"]),
             "duration": n["lengthSeconds"]} for n in (e["node"] for e in user["videos"]["edges"])]


# ---------- chat ----------
def _twitch(body: dict, ctx: Context | None = None) -> dict:
    return request_json("https://gql.twitch.tv/gql", twitch_pace, body, {"Client-ID": TWITCH_CLIENT,
                                                                       "Content-Type": "application/json"}, ctx)


def kick_page(vod: Vod, offset: int, ctx: Context) -> Page:
    """The last messages (about 25) up to and including second `offset`."""
    cursor = int((vod.started + offset + 1) * 1_000_000)
    url = f"https://web.kick.com/api/v1/chat/{vod.channel_id}/history?cursor={cursor}"
    data = request_json(url, kick_pace, ctx=ctx).get("data")
    if data is None:
        raise SourceError("chat_unavailable")
    found = sorted((iso_time(m["created_at"]) - vod.started, str(m["user_id"]), m["content"])
                   for m in data.get("messages") or [])
    # the oldest second may be cut in half, so it does not count as complete
    first = int(found[0][0]) + 1 if found else offset - EMPTY_PAGE
    return [m for m in found if m[0] >= 0], max(0, min(first, offset)), offset + 1


def twitch_page(vod: Vod, offset: int, ctx: Context) -> Page:
    """The messages (about 50) from second `offset` on."""
    data = _twitch({"operationName": "VideoCommentsByOffsetOrCursor",
                    "variables": {"videoID": vod.url.rsplit("/", 1)[1], "contentOffsetSeconds": offset},
                    "extensions": {"persistedQuery": {"version": 1, "sha256Hash": TWITCH_COMMENTS}}}, ctx)
    if data.get("errors"):
        raise SourceError("chat_unavailable")
    comments = ((data.get("data") or {}).get("video") or {}).get("comments") or {}
    found = []
    for node in (e["node"] for e in comments.get("edges") or []):
        text = "".join(f.get("text") or "" for f in node["message"]["fragments"] or [])
        user = (node.get("commenter") or {}).get("id") or node["id"]
        found.append((float(node["contentOffsetSeconds"]), str(user), text))
    found = [m for m in found if m[0] >= offset]
    last = int(found[-1][0]) if found else offset + EMPTY_PAGE
    return found, offset, max(last, offset + 1)


PAGES = {"kick": kick_page, "twitch": twitch_page}
