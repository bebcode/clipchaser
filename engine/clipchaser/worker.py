"""The task queue: scan -> fetch -> transcribe -> check -> render, in three lanes."""

import contextlib
import ctypes
import json
import logging
import os
import queue
import shutil
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from . import config, cover, moments, notify, review, sources, voice
from .camera import alike, cam_by_size, find_cam, holds, sample, usual_frame
from .captions import HEATED
from .footage import look
from .media import Cancelled, Context, MediaError, codecs, duration_of, ffmpeg, from_zero, hls_input, part_of
from .render import render
from .speech import has_gpu, listen, load, transcribe
from .spelling import correct
from .store import Store

log = logging.getLogger("clipchaser")
SAMPLE_CAM = (36, 684, 639, 360)  # its streamer is a drawing, which face detection does not see
SAMPLE_GAME_X = 0.66  # beside the webcam
PAD = 15  # seconds fetched around a moment, so it can still be made longer in the editor
LANES = {"scan": ("scan", 1), "fetch": ("fetch", 2), "transcribe": ("heavy", 1), "check": ("heavy", 1),
         "render": ("heavy", 1)}
ROOM = 1_000_000_000  # bytes that have to be free before a video is downloaded or made
ADDRESS_LIFE = 1200  # stream addresses are signed and expire


def new_edit(start: float, end: float) -> dict:
    return {"start": start, "end": end, "hook": "", "hook_on": True, "hook_style": None,
            "layout": "blur", "cam": None, "game_x": 0.5, "light": 0, "hide": [], "captions": True,
            "words": [], "style": None, "censor": None, "cuts": []}  # None: as in the profile


def _measured(clips: list[dict]) -> list[tuple]:
    """The webcam frames that count when clips are compared. Clips made before 1.2.6 do not say how theirs was found."""
    return [tuple(c["cam"]) for c in clips if c.get("framed") and c.get("measured", True)]


def _sure(clips: list[dict]) -> list[tuple]:
    """Those that two clips agree on: a wall or a window in the game is taken for a webcam now and then."""
    cams = _measured(clips)
    return [a for a in cams if sum(alike(a, b) for b in cams) >= 2]


class Worker:
    def __init__(self, store: Store, publish: Callable[[dict], None]):
        self.store = store
        self.publish = publish
        self.queues = {lane: queue.Queue() for lane, _ in LANES.values()}
        self.running: dict[str, Context] = {}
        self.covering = threading.Lock()
        self.addresses: dict[str, tuple[float, sources.Vod]] = {}
        self.lock = threading.Lock()
        self.closing = False

    # ---------- queue ----------
    def start(self) -> None:
        for left in (config.DATA / "streams").glob("*/*/*.part.mp4"):  # the app was killed while it was written
            with contextlib.suppress(OSError):
                left.unlink()
        for lane, size in set(LANES.values()):
            for _ in range(size):
                threading.Thread(target=self._loop, args=(lane,), daemon=True, name=f"clipchaser-{lane}").start()
        for task in self.store.list("tasks"):
            if task["state"] in ("queued", "running"):  # the app was closed in the middle
                self.store.update("tasks", task["id"], state="queued", progress=0)
                self.queues[LANES[task["kind"]][0]].put(task["id"])
        for stream in self.store.list("streams"):  # clips made before there was a check
            self._check_new(stream["id"])
        if sys.platform == "win32":
            threading.Thread(target=self._stay_awake, daemon=True, name="clipchaser-awake").start()

    def _stay_awake(self) -> None:
        """A long scan must not end because nobody touched the computer. The screen may still go dark."""
        while not self.closing:
            if self.running:
                ctypes.windll.kernel32.SetThreadExecutionState(0x1)  # ES_SYSTEM_REQUIRED: starts the idle time anew
            time.sleep(30)

    def close(self) -> None:
        self.closing = True  # tasks stay "running" in the store and are queued again on the next start
        for ctx in list(self.running.values()):
            ctx.stop.set()

    def busy(self) -> bool:
        return any(t["state"] in ("queued", "running") for t in self.store.list("tasks"))

    def enqueue(self, kind: str, stream_id: str, clip_id: str | None = None) -> dict:
        with self.lock:
            for t in self.store.list("tasks", stream_id):
                if t["kind"] == kind and t["clip_id"] == clip_id and t["state"] == "queued":
                    return t
            task = self.store.add("tasks", {"kind": kind, "stream_id": stream_id, "clip_id": clip_id, "state": "queued",
                                            "progress": 0, "message": "", "error": ""})
        self.queues[LANES[kind][0]].put(task["id"])
        self.publish({"type": "task", "task": task})
        return task

    def cancel(self, task_id: str) -> None:
        with self.lock:
            ctx = self.running.get(task_id)
            task = self.store.get("tasks", task_id)
            if ctx:
                ctx.stop.set()
            elif task and task["state"] == "queued":
                self._set(task_id, state="cancelled")

    def cancel_stream(self, stream_id: str) -> None:
        for t in self.store.list("tasks", stream_id):
            self.cancel(t["id"])
        deadline = time.monotonic() + 10  # let ffmpeg release the files before they are deleted
        ids = {t["id"] for t in self.store.list("tasks", stream_id)}
        while ids & self.running.keys() and time.monotonic() < deadline:
            time.sleep(0.1)

    def _set(self, task_id: str, **fields) -> None:
        task = self.store.update("tasks", task_id, **fields)
        if task:
            self.publish({"type": "task", "task": task})

    def _loop(self, lane: str) -> None:
        while True:
            task_id = self.queues[lane].get()
            if self.closing:
                return
            try:
                self._run(task_id)
            except Exception:  # also around the task nothing may stop the lane: every later one would wait for ever
                if not self.closing:
                    log.exception("the %s lane goes on after an error", lane)

    def _run(self, task_id: str) -> None:
        ctx = Context()
        with self.lock:
            task = self.store.get("tasks", task_id)
            if not task or task["state"] != "queued":
                return
            self.running[task_id] = ctx
        sent = kept = 0.0

        def report(value: float, message: str, task=task) -> None:
            nonlocal sent, kept
            if time.monotonic() - kept > 3:  # for a panel opened in the middle of the task
                kept = time.monotonic()
                self.store.update("tasks", task["id"], progress=value, message=message)
            if time.monotonic() - sent > 0.4:
                sent = time.monotonic()
                self.publish({"type": "task", "task": {**task, "state": "running", "progress": value, "message": message}})

        ctx._report = report
        self._set(task_id, state="running", progress=0, error="")
        try:
            if task["kind"] in ("fetch", "render") and shutil.disk_usage(config.DATA).free < ROOM:
                raise MediaError("disk_full")
            getattr(self, f"_{task['kind']}")(task, ctx)
            self._set(task_id, state="done", progress=1, message="")
        except Cancelled:
            if not self.closing:
                self._set(task_id, state="cancelled")
        except (sources.SourceError, MediaError) as e:
            log.warning("task %s failed: %s %s", task["kind"], e, getattr(e, "detail", ""))
            self._set(task_id, state="failed", error=str(e))
        except Exception as e:  # a bug in one task must not stop the lane
            log.exception("task %s failed", task["kind"])
            full = isinstance(e, OSError) and e.errno == 28
            self._set(task_id, state="failed", error="disk_full" if full else "unexpected")
        finally:
            self.running.pop(task_id, None)
        if task["kind"] == "scan":
            self._tell(task_id)
        if task["kind"] in ("scan", "transcribe"):
            self._check_new(task["stream_id"], after_scan=task["kind"] == "scan")

    def _tell(self, task_id: str) -> None:
        task = self.store.get("tasks", task_id)
        stream = task and self.store.get("streams", task["stream_id"])
        if not stream or stream.get("sample") or task["state"] not in ("done", "failed"):
            return
        try:
            notify.scan_ended(task["state"], len(self.store.list("clips", stream["id"])), stream["title"])
        except OSError as e:  # the clips matter more than the message
            log.warning("could not notify: %s", e)

    def _check_new(self, stream_id: str, after_scan: bool = False) -> None:
        """Check the clips that have captions. During a scan it waits: the stream is still being heard."""
        stream = self.store.get("streams", stream_id)
        if not stream or stream.get("sample"):
            return
        if any(t["kind"] == "scan" and t["state"] in ("queued", "running") for t in self.store.list("tasks", stream_id)):
            return
        for clip in self.store.list("clips", stream_id):
            known = clip.get("problems")
            again = known is None or (after_scan and any(p["kind"] == "once" for p in known))
            if again and clip["ready"] and clip["transcribed"] and clip["state"] != "rejected":
                self.enqueue("check", stream_id, clip["id"])

    # ---------- files ----------
    def folder(self, stream_id: str, clip_id: str | None = None) -> Path:
        path = config.DATA / "streams" / stream_id
        path = path / clip_id if clip_id else path
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _clip(self, clip_id: str, **fields) -> dict:
        clip = self.store.update("clips", clip_id, **fields)
        if clip is None:
            raise Cancelled
        self.publish({"type": "clip", "id": clip_id, "stream_id": clip["stream_id"]})
        return clip

    def _stream(self, stream_id: str, **fields) -> dict:
        stream = self.store.update("streams", stream_id, **fields)
        if stream is None:
            raise Cancelled
        self.publish({"type": "stream", "id": stream_id})
        return stream

    def _vod(self, stream: dict) -> sources.Vod:
        known = self.addresses.get(stream["id"])
        if known and time.monotonic() - known[0] < ADDRESS_LIFE:
            return known[1]
        vod = sources.resolve(stream["url"])
        self.addresses[stream["id"]] = (time.monotonic(), vod)
        return vod

    def disk(self) -> dict:
        """What each stream takes, and what the rejected clips would give back."""
        seen: set[tuple] = set()

        def size(folder: Path) -> int:
            total = 0
            for file in folder.rglob("*"):
                with contextlib.suppress(OSError):  # a file that a task just moved
                    info = file.stat()
                    if file.is_file() and (info.st_dev, info.st_ino) not in seen:  # versions of a clip share the footage
                        seen.add((info.st_dev, info.st_ino))
                        total += info.st_size
            return total

        streams, rejected = [], 0
        for stream in reversed(self.store.list("streams")):
            clips = sorted(self.store.list("clips", stream["id"]), key=lambda c: c["state"] == "rejected")
            folders = [(c["state"] == "rejected" and c["ready"], size(self.folder(stream["id"], c["id"]))) for c in clips]
            rejected += sum(n for free, n in folders if free)
            streams.append({"id": stream["id"], "title": stream["title"],
                            "size": sum(n for _, n in folders) + size(self.folder(stream["id"]))})
        return {"streams": streams, "rejected": rejected}

    def empty_rejected(self) -> None:
        """Delete the videos of the rejected clips. The moments stay listed, so a new scan does not bring them back."""
        for clip in self.store.list("clips"):
            with self.store.lock:
                now = self.store.get("clips", clip["id"])
                if not now or now["state"] != "rejected" or not now["ready"]:
                    continue
                self._clip(clip["id"], ready=False, emptied=True, transcribed=False, output=None, cover_at=None)
            for task in self.store.list("tasks", clip["stream_id"]):
                if task["clip_id"] == clip["id"]:
                    self.cancel(task["id"])
            shutil.rmtree(config.DATA / "streams" / clip["stream_id"] / clip["id"], ignore_errors=True)

    # ---------- tasks ----------
    def add_clip(self, stream: dict, start: int, end: int, score: float | None, chat: list[str],
                 laughter: float = 0, heard: bool = False) -> dict:
        clip = self.store.add("clips", {
            "stream_id": stream["id"], "start": start, "end": end, "score": score, "chat": chat,
            "laughter": laughter, "heard": heard, "state": "new", "title": "", "description": None,
            "ready": False, "transcribed": False, "cam": None, "framed": False, "measured": False, "cover": None,
            "edit": new_edit(0, end - start), "revision": 0, "output": None})
        self.publish({"type": "clip", "id": clip["id"], "stream_id": stream["id"]})
        self.enqueue("fetch", stream["id"], clip["id"])
        return clip

    def copy_clip(self, clip: dict) -> dict:
        """The same moment once more, to be edited in another way."""
        source = self.folder(clip["stream_id"], clip["id"])
        same = {k: v for k, v in clip.items() if k not in ("id", "created")}
        clips = self.store.list("clips", clip["stream_id"])
        version = 1 + max(c.get("version", 1) for c in clips if c["start"] == clip["start"])
        new = self.store.add("clips", {
            **same, "version": version, "state": "kept", "output": None, "ready": False, "cover_at": None,
            "shared_at": None})
        folder = self.folder(clip["stream_id"], new["id"])
        for name in ("src.mp4", "poster.jpg"):
            try:
                os.link(source / name, folder / name)  # the footage is never changed in place, so both can share it
            except OSError:
                shutil.copy(source / name, folder / name)
        return self._clip(new["id"], ready=True)

    def _scan(self, task: dict, ctx: Context) -> None:
        stream = self.store.get("streams", task["stream_id"])
        if not stream:
            raise Cancelled
        hearing, pool = Context(), ThreadPoolExecutor(1)
        try:
            self._find(stream, pool, hearing, ctx)
        finally:
            hearing.stop.set()
            pool.shutdown(wait=False)

    def _find(self, stream: dict, pool: ThreadPoolExecutor, hearing: Context, ctx: Context) -> None:
        profile, chat = config.load_profile(), None
        early: list[tuple] = []

        def there() -> list[tuple]:
            # from an earlier scan, or added by hand a moment ago: these stay
            return [(c["start"], c["end"]) for c in self.store.list("clips", stream["id"])]

        def hear(source: list) -> Future | None:
            # while chat is read: one waits for the network, the other for the graphics card
            if profile.listen and profile.language in HEATED:
                return pool.submit(listen, source, stream["duration"], profile.language,
                                   self.folder(stream["id"]) / "speech.jsonl", hearing)

        def share(wanted: int) -> tuple[int, int]:
            count = max(0, wanted - len(there()))
            if not speech:
                return count, count
            talk = moments.talk_share(self.store.list("clips"))
            if chat is not None:  # chat finds fewer dull ones; speech stays for a stream that few people watch
                talk /= 2
            return count, count - round(count * talk)

        def add(found: list[tuple], heard: bool = False) -> int:
            messages = chat.messages() if chat else []
            for start, end, *score in found:
                self.add_clip(stream, start, end, score[0] if score else None, moments.top_words(messages, start, end),
                              round(moments.laughter(messages, start, end), 2), heard)
            return len(found)

        def busiest(counts: list[float], n: int, taken: list[tuple]) -> list[tuple]:
            if not chat:
                return moments.find_moments(counts, n, taken)
            return moments.funniest(moments.find_moments(counts, moments.pool(n), taken), chat.messages(), n)

        def show_early(counts: list[float], until: int, read: float) -> None:
            """The best of the part that is read, so there is something to watch while the rest is still coming in."""
            n = int(from_chat * read)
            if moments.thin(counts, chat.messages(), n or 1):
                return
            taken = there()
            found = [m for m in busiest(counts, n, [m for m in taken if m not in early])
                     if m[1] <= until and not _overlaps(m, taken)][:max(0, n - len(early))]
            early.extend(m[:2] for m in found)
            add(found)

        if stream["platform"] == "file":
            wanted = profile.clip_count or moments.clip_count(stream["duration"])
            sample = stream.get("sample")  # brings its own chat and words, so it needs no download
            speech = None if sample else hear(["-i", stream["file"]])
            count, from_chat = share(wanted)
            if sample:
                chat = moments.ChatLog(self.folder(stream["id"]) / "chat.jsonl")
                counts = chat.counts(stream["duration"])
            else:
                counts = moments.scan_loudness(Path(stream["file"]), stream["duration"], ctx)
        else:
            ctx.progress(0, "address")
            vod = self._vod(stream)
            stream = self._stream(stream["id"], url=vod.url, title=vod.title, channel=vod.channel, duration=vod.duration,
                                  started=vod.started)
            wanted = profile.clip_count or moments.clip_count(vod.duration)
            speech = hear([*hls_input(), "-i", vod.sound or vod.media])
            chat = moments.ChatLog(self.folder(stream["id"]) / "chat.jsonl")
            count, from_chat = share(wanted)
            counts = moments.scan_chat(vod, chat, max(from_chat, (wanted + 1) // 2), ctx, lambda: self._stream(
                stream["id"], hype=chat.curve(vod.duration)), show_early)
        self._stream(stream["id"], hype=moments.buckets(counts))
        if stream["platform"] != "file" and moments.thin(counts, chat.messages(), wanted):
            sound = self._vod(stream)  # reading chat can outlast the address
            laughs = voice.laughing([*hls_input(), "-i", sound.sound or sound.media], stream["duration"], ctx)
            if laughs is not None:  # few people in chat, or none: what they write says little, better a few clips than dull ones
                add(voice.moments(laughs, count - len(early), stream["duration"], there()), heard=True)
                if speech:
                    self._heard(speech, hearing, ctx)  # kept for the check of the captions
                count = from_chat = 0
        # chosen as if nothing was shown early: a guess that did not last is an extra clip, it takes no better one's place
        taken = there()
        best = busiest(counts, from_chat, [m for m in taken if m not in early])
        add([m for m in best if not _overlaps(m, taken)])
        # what chat found is there to watch while the rest of the speech is heard
        left = count - len(best)
        if speech and left:
            left -= add(moments.find_talk(self._heard(speech, hearing, ctx), left, profile.language, there(),
                                          chat.messages() if chat else ()), heard=True)
            add(busiest(counts, left, there()))
        if stream["platform"] != "file":
            chat.forget_people()
        # while the streamer looks through the clips; the first time this also downloads the model
        if not stream.get("sample"):
            threading.Thread(target=load, daemon=True).start()

    @staticmethod
    def _heard(speech: Future, hearing: Context, ctx: Context) -> list[dict]:
        while not speech.done():
            ctx.progress(hearing.done, "listen")
            ctx.stop.wait(0.5)
        try:
            return speech.result()
        except (MediaError, RuntimeError, OSError) as e:  # chat alone is still a result
            log.warning("could not listen to the stream: %s", e)
            return []

    def _fetch(self, task: dict, ctx: Context) -> None:
        part = part_of(config.DATA / "streams" / task["stream_id"] / task["clip_id"] / "src.mp4")
        try:
            self._bring(task, ctx, part)
        finally:
            with contextlib.suppress(OSError):  # left by a failure or a stop
                part.unlink(missing_ok=True)

    def _bring(self, task: dict, ctx: Context, part: Path) -> None:
        clip, stream = self.store.get("clips", task["clip_id"]), self.store.get("streams", task["stream_id"])
        if not clip or not stream:
            raise Cancelled
        folder = self.folder(stream["id"], clip["id"])
        first, last = max(0, clip["start"] - PAD), min(stream["duration"], clip["end"] + PAD)
        src = folder / "src.mp4"
        copy = ["-c", "copy"]
        if stream["platform"] == "file":
            where, media = [], stream["file"]
            if not _browser_can_play(Path(media)):
                copy = ["-c:v", "libx264", "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-b:a", "192k"]
        else:
            where, media = hls_input(), self._vod(stream).media
        for wait in (5, 20, None):  # seconds before the next try: connections drop during a long queue
            try:
                ffmpeg(["-ss", first, *where, "-i", media, "-t", last - first, "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn",
                        *copy, "-movflags", "+faststart", part], ctx, last - first, "download", span=(0, 0.8))
                length = duration_of(part)
                if stream["platform"] != "file" and length < last - first - 5:  # ffmpeg skips what it cannot download
                    raise MediaError("connection")
                break
            except MediaError as e:
                if stream["platform"] == "file" or str(e) == "disk_full":
                    raise
                if wait is None:
                    raise MediaError("connection", e.detail) from None
                ctx.stop.wait(wait)
                ctx.check()
        first += from_zero(part, ctx)
        part.replace(src)
        ctx.progress(0.85, "camera")
        start, end = max(0, round(clip["start"] - first, 2)), min(clip["end"] - first, length)
        known = ([SAMPLE_CAM] if stream.get("sample") else
                 _sure(self.store.list("clips", stream["id"])))
        cam, framed, measured = find_cam(src, start, end, known)
        ffmpeg(["-ss", (start + end) / 2, "-i", src, "-frames:v", 1, "-vf", "scale=640:-2", "-q:v", 4, folder / "poster.jpg"],
               ctx)
        shows = {} if stream.get("sample") else look(src, start, end, cam if framed else None)
        edit = {**new_edit(start, end), "layout": "cam" if framed else "blur", "cam": cam}
        if stream.get("sample"):
            edit["game_x"] = SAMPLE_GAME_X
        self._clip(clip["id"], ready=True, emptied=False, src_start=first, src_length=length, cam=cam, framed=framed,
                   measured=measured, problems=None, edit=edit, revision=0, **shows)
        if framed and not stream.get("sample"):
            self._agree_on_frame(stream["id"], clip["id"], cam)
        # captions are part of watching a clip; without a graphics card they take too long to make for every candidate
        if has_gpu() or stream.get("sample") or self.store.get("clips", clip["id"])["state"] == "kept":
            self.enqueue("transcribe", stream["id"], clip["id"])

    def _agree_on_frame(self, stream_id: str, clip_id: str, cam: tuple) -> None:
        """A webcam keeps its size. Look for the frame the stream's clips agree on in the clips that came without one,
        and in those that measured another: the edge of the game or of a window next to it can pass for a side. When three
        clips agree, a frame of quite another width that does not hold theirs is people or a wall in the game."""
        clips = [c for c in self.store.list("clips", stream_id) if c["ready"]]
        usual, votes = usual_frame(_measured(clips))
        if not votes:
            return
        news = alike(cam, usual)
        agree = sum(bool(c.get("framed")) and alike(c["cam"], usual) for c in clips)
        for clip in clips:
            # without a frame: looked at when a second clip confirms it
            other = clip.get("framed") and not alike(clip["cam"], usual)
            if (news and votes == 2 and not clip.get("framed")) or (other and votes >= 2 and (news or clip["id"] == clip_id)):
                src = self.folder(stream_id, clip["id"]) / "src.mp4"
                box = cam_by_size(sample(src, clip["edit"]["start"], clip["edit"]["end"]), [usual] * votes,
                                  clip["cam"])
                if box and other and not holds(box, clip["cam"]):
                    box = None
                fake = not box and other and agree >= 3 and abs(clip["cam"][2] - usual[2]) > 0.15 * usual[2]
                with self.store.lock:
                    now = self.store.get("clips", clip["id"])
                    if not now or now["revision"] or now["output"]:  # never over the streamer's own edit
                        continue
                    if box:
                        self._clip(clip["id"], cam=box, framed=True, measured=False,
                                   edit={**now["edit"], "layout": "cam", "cam": box})
                    elif fake:
                        self._clip(clip["id"], framed=False, measured=False, edit={**now["edit"], "layout": "blur"})

    def _words(self, clip: dict, ctx: Context) -> dict:
        src = self.folder(clip["stream_id"], clip["id"]) / "src.mp4"
        stream = self.store.get("streams", clip["stream_id"])
        if stream and stream.get("sample"):
            said = json.loads((self.folder(stream["id"]) / "words.json").read_text("utf-8"))
            first, last = clip["src_start"], clip["src_start"] + clip["src_length"]
            words = [{**w, "start": round(w["start"] - first, 2), "end": round(w["end"] - first, 2)}
                     for w in said if first <= w["start"] and w["end"] <= last]
        else:
            words = transcribe(src, config.load_profile().language, ctx)
        profile = config.load_profile()  # as it is now: a word may have been added meanwhile
        words = correct(words, profile.dictionary, profile.language)
        with self.store.lock:  # the rest of the edit may have changed while Whisper was running
            now = self.store.get("clips", clip["id"])
            if not now:
                raise Cancelled
            edit = {**now["edit"], "words": words}
            if not now["revision"] and words:  # never over the streamer's own edit
                edit["start"], edit["end"] = moments.settle(edit["start"], edit["end"], words, now["src_length"])
            return self._clip(clip["id"], transcribed=True, edit=edit, problems=None,
                              revision=now["revision"] + bool(now["output"]))  # not an edit of the streamer

    def _transcribe(self, task: dict, ctx: Context) -> None:
        clip = self.store.get("clips", task["clip_id"])
        if not clip or not clip["ready"]:
            raise Cancelled
        self._words(clip, ctx)

    def _check(self, task: dict, ctx: Context) -> None:
        """Look for what is wrong with a clip. With nothing wrong it is prepared by itself, if the streamer wants that."""
        clip, stream = self.store.get("clips", task["clip_id"]), self.store.get("streams", task["stream_id"])
        if not clip or not stream or not clip["ready"] or not clip["transcribed"]:
            return
        ctx.progress(0, "check")
        profile, folder, edit = config.load_profile(), self.folder(stream["id"]), clip["edit"]
        shows = {} if "dark" in clip else look(folder / clip["id"] / "src.mp4", edit["start"], edit["end"],
                                               clip["cam"] if clip["framed"] else None)
        second = review.second_hearing(folder / "speech.jsonl", profile.language, clip["src_start"],
                                       clip["src_start"] + clip["src_length"])
        with self.store.lock:
            now = self.store.get("clips", clip["id"])
            if not now or not now["ready"] or not now["transcribed"]:
                return
            now = {**now, **shows, "second": second}
            untouched = not now["revision"] and not now["output"]
            if second and untouched:  # never over the streamer's own edit
                now["edit"] = {**now["edit"], "words": review.bleep_missed(now["edit"]["words"], second, profile)}
            found = review.problems(now, profile, review.has_chat(stream))
            fine = profile.auto and untouched and now["state"] == "new" and not found
            self._clip(clip["id"], **shows, second=second, edit=now["edit"], problems=found,
                       **({"state": "kept", "auto": True} if fine else {}))
        if fine:
            self.enqueue("render", stream["id"], clip["id"])

    def _faces_of_other_days(self, stream_id: str) -> list[tuple[Path, dict]]:
        """For the covers of a stream without a sure webcam: the newest clips of the channel that show it."""
        channel = (self.store.get("streams", stream_id) or {}).get("channel")
        streams = [s for s in self.store.list("streams") if channel and s["channel"] == channel and s["id"] != stream_id]
        for stream in sorted(streams, key=lambda s: s["started"], reverse=True):
            if found := self._with_webcam(self.store.list("clips", stream["id"])):
                return found
        return []

    def _with_webcam(self, clips: list[dict]) -> list[tuple[Path, dict]]:
        sure = _sure(clips)
        return [(src, c["edit"]) for c in clips
                if c["ready"] and c.get("framed") and c["edit"]["cam"] and any(alike(c["cam"], cam) for cam in sure)
                and (src := self.folder(c["stream_id"], c["id"]) / "src.mp4").exists()]

    def make_cover(self, clip_id: str, ctx: Context, again: bool = True) -> None:
        with self.covering:  # one at a time, and the last choice wins
            clip = self.store.get("clips", clip_id)
            if not clip:
                raise Cancelled
            if not again and clip.get("cover_at") and clip.get("cover_revision") == clip["revision"]:
                return  # made while this one waited
            folder = self.folder(clip["stream_id"], clip_id)
            clips = sorted(self.store.list("clips", clip["stream_id"]), key=lambda c: c["start"])
            turn = sum(c["start"] < clip["start"] and c["state"] != "rejected" for c in clips)
            others = tuple(self._with_webcam([c for c in clips if c["id"] != clip_id])
                           or self._faces_of_other_days(clip["stream_id"]))
            mine = clip["edit"]["cam"]
            # a frame the streamer chose is right; one that no other clip has may be a part of the game
            sure = bool(mine) and (mine != clip["cam"] or not clip["framed"] or any(alike(mine, cam) for cam in _sure(clips)))
            cover.make(folder / "src.mp4", folder / "cover.jpg", clip, config.load_profile(), ctx, turn, others, sure)
            self._clip(clip_id, cover_at=time.time(), cover_revision=clip["revision"])

    def _render(self, task: dict, ctx: Context) -> None:
        clip = self.store.get("clips", task["clip_id"])
        if not clip or not clip["ready"]:
            raise Cancelled
        if not clip["transcribed"]:
            clip = self._words(clip, ctx)
        folder = self.folder(clip["stream_id"], clip["id"])
        out = folder / "clip.mp4"
        try:
            render(folder / "src.mp4", out, folder / "work", clip["edit"], config.load_profile(), config.avatar_path(), ctx)
        finally:
            shutil.rmtree(folder / "work", ignore_errors=True)
        try:
            self.make_cover(clip["id"], ctx)
        except Cancelled:
            raise
        except Exception:  # the video matters more
            log.exception("no cover for %s", clip["id"])
        self._clip(clip["id"], output={"at": time.time(), "size": out.stat().st_size, "duration": duration_of(out),
                                       "revision": clip["revision"]})


def _overlaps(moment: tuple, others: list[tuple]) -> bool:
    return any(a < moment[1] and moment[0] < b for a, b in others)


def _browser_can_play(path: Path) -> bool:
    streams = codecs(path)
    return ("h264", "yuv420p") in streams and all(name in ("h264", "aac", "mp3", "mp3float") for name, _ in streams)
