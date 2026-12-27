"""HTTP API for the panel. It listens on this computer only."""

import asyncio
import contextlib
import filecmp
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from platformdirs import user_downloads_path
from pydantic import BaseModel, Field, model_validator

from . import (
    __version__,
    captions,
    config,
    cover,
    fonts,
    models,
    notify,
    place,
    report,
    review,
    sources,
    speech,
    startup,
    updates,
)
from .follow import Follower
from .media import NO_WINDOW, Context, MediaError, duration_of
from .render import save_sound, sound_file
from .spelling import correct
from .store import Store
from .worker import Worker, new_edit

log = logging.getLogger("clipchaser")
LOCAL = {"127.0.0.1", "localhost", "::1"}
VIDEO_TYPES = {".mp4", ".mkv", ".mov", ".webm", ".flv", ".ts", ".avi", ".m4v"}
MIN_CLIP, MAX_CLIP = 3, 180
HAIR = 0.01  # 3.1 - 0.1 is a hair less than 3 for a computer
DELETED = ".deleted"  # marks a folder that could not be emptied yet
SAFE = {
    # the browser itself refuses to let the panel talk to any other address
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; "
                               "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class PanelNews(StreamingResponse):
    """A panel that goes away while a line is sent to it leaves body() waiting at that line, and its `finally` runs whenever
    Python cleans up. Until then it would count as open, and ClipChaser would not end."""

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.body_iterator.aclose()


class Events:
    """Sends worker news to every open panel."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[asyncio.Queue] = set()

    def publish(self, event: dict | None) -> None:
        """None ends the connections: the server waits for them before it stops."""
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self._send, event)

    def _send(self, event: dict | None) -> None:
        for q in self.clients:
            if q.qsize() < 1000:
                q.put_nowait(event)


class NewStream(BaseModel):
    url: str = Field(max_length=500)


class NewClip(BaseModel):
    start: int = Field(ge=0)
    end: int

    @model_validator(mode="after")
    def length(self):
        if not MIN_CLIP <= self.end - self.start <= MAX_CLIP:
            raise ValueError("clip_length")
        return self


class WordIn(BaseModel):
    text: str = Field(max_length=80)
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(ge=0, allow_inf_nan=False)
    censor: bool | None = None


Area = Annotated[list[int], Field(min_length=4, max_length=4)]  # x, y, width, height in a 1920x1080 stream
Second = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class EditIn(BaseModel):
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(allow_inf_nan=False)
    hook: str = Field("", max_length=80)
    hook_on: bool = True
    hook_style: config.HookStyle | None = None
    layout: Literal["cam", "blur", "fill"] = "blur"
    cam: Area | None = None
    hide: list[Area] = Field(default_factory=list, max_length=5)
    game_x: float = Field(0.5, ge=0, le=1)
    light: float = Field(0, ge=0, le=1)
    captions: bool = True
    words: list[WordIn] = Field(default_factory=list, max_length=2000)
    style: config.CaptionStyle | None = None
    censor: bool | None = None
    cuts: list[tuple[Second, Second]] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def valid(self):
        if not MIN_CLIP - HAIR <= self.end - self.start <= MAX_CLIP + HAIR:
            raise ValueError("clip_length")
        if any(b <= a for a, b in self.cuts):
            raise ValueError("cuts")
        if self.cam:  # one measured by an older version may reach a few pixels past the picture
            x, y, w, h = self.cam
            if x + w <= 1925 and y + h <= 1085:
                self.cam = [x, y, min(w, 1920 - x), min(h, 1080 - y)]
        for x, y, w, h in [*([self.cam] if self.cam else []), *self.hide]:
            if x < 0 or y < 0 or w < 64 or h < 36 or x + w > 1920 or y + h > 1080:
                raise ValueError("cam_box")
        return self


class ClipPatch(BaseModel):
    state: Literal["new", "kept", "rejected"] | None = None
    reason: Literal["dull", "rights", "cut"] | None = None  # why it was rejected
    title: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=5000)  # sent as null: the panel writes it
    edit: EditIn | None = None
    shared: bool | None = None  # the streamer has put the video online


class Switch(BaseModel):
    on: bool


class PlaceIn(BaseModel):
    path: str = Field(max_length=1000)


class CoverIn(BaseModel):
    """What the streamer chose for the cover. None: ClipChaser chooses."""

    text: str | None = Field(None, max_length=80)
    face: str | None = Field(None, pattern=r"^([0-9a-f]{12}|clip|none)$")
    at: float | None = Field(None, ge=0)  # seconds of the source
    look: float | None = Field(None, ge=0)  # the same for the webcam picture
    kind: Literal["split", "card", "close", "front", "scene"] | None = None
    colour: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    y: float | None = Field(None, ge=0, le=1)  # middle of the words, down the cover


def create_app(start_worker: bool = True) -> FastAPI:
    config.DATA.mkdir(parents=True, exist_ok=True)
    for left in (config.DATA / "streams").glob(f"*/{DELETED}"):
        shutil.rmtree(left.parent, ignore_errors=True)
    store = Store(config.DATA / "clipchaser.db")
    place.empty_old()
    events = Events()
    worker = Worker(store, events.publish)

    adding = threading.Lock()  # a double click must not add a stream twice

    def add_link(url: str, **known) -> dict:
        platform, url = sources.normalise(url)
        with adding:
            stream = next((s for s in store.list("streams") if s["url"] == url), None)
            if stream:
                return stream
            stream = store.add("streams", {"platform": platform, "url": url, "title": "", "channel": "", "duration": 0,
                                           "started": 0, "hype": [], **known})
        worker.enqueue("scan", stream["id"])
        events.publish({"type": "stream", "id": stream["id"]})
        return stream

    follower = Follower(lambda video: add_link(video["url"], title=video["title"], started=video["started"]))

    def follow_again() -> None:
        if start_worker:
            follower.start()

    @contextlib.asynccontextmanager
    async def lifespan(_):
        events.loop = asyncio.get_running_loop()
        if start_worker:
            worker.start()
            threading.Thread(target=news.watch, daemon=True, name="clipchaser-news",
                             args=(lambda: config.load_profile().auto_update, lambda: not at_work(),
                                   lambda: startup.on() and not app.state.in_use())).start()
        follow_again()
        yield
        news.closing.set()
        follower.pause()
        worker.close()
        models.close()

    app = FastAPI(title="ClipChaser", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store, app.state.worker = store, worker
    app.state.updates = news = updates.Updates()
    app.state.move = move = place.Move()
    app.state.end = lambda: None  # __main__ ends the program with this
    app.state.close_panels = lambda: events.publish(None)
    writing = set()  # requests that may change something
    # a panel is open, or something is still being made
    app.state.in_use = lambda: bool(events.clients or occupied())

    def at_work() -> bool:
        return (worker.busy() or move.progress is not None or news.fixing
                or any(m["progress"] is not None for m in models.every()))

    def occupied() -> bool:
        return at_work() or news.progress is not None

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # Host: a website that points its own domain at 127.0.0.1 must not reach the API.
        # Origin: neither may a page in another tab send commands.
        # Sec-Fetch: nor show the panel or a file from it inside itself. A plain link to the panel is fine.
        origin = request.headers.get("origin")
        host = urlsplit(f"//{request.headers.get('host', '')}").hostname
        if host not in LOCAL or (request.method not in ("GET", "HEAD") and origin and urlsplit(origin).hostname not in LOCAL):
            return JSONResponse({"detail": "forbidden"}, 403)
        if request.headers.get("sec-fetch-site") == "cross-site" and request.headers.get("sec-fetch-dest") != "document":
            return JSONResponse({"detail": "forbidden"}, 403)
        writes = request.method not in ("GET", "HEAD")
        if writes and move.progress is not None:  # it would be lost with the old folder
            return JSONResponse({"detail": "moving"}, 409)
        if writes:
            writing.add(request)
        try:
            response = await call_next(request)
        finally:
            writing.discard(request)
        response.headers.update(SAFE)
        return response

    @app.exception_handler(sources.SourceError)
    @app.exception_handler(MediaError)
    @app.exception_handler(place.PlaceError)
    async def readable(_, error):
        return JSONResponse({"detail": str(error)}, 422)

    @app.exception_handler(OSError)
    async def system_error(_, error):
        full = error.errno == 28 or getattr(error, "winerror", None) in (39, 112)
        log.error("a request failed", exc_info=error)
        return JSONResponse({"detail": "disk_full" if full else "unexpected"}, 507 if full else 500)

    def need(table: str, id: str) -> dict:
        doc = store.get(table, id)
        if not doc:
            raise HTTPException(404, "gone")
        return doc

    def without_second(clip: dict) -> dict:
        """The second hearing is only for the check."""
        return {k: v for k, v in clip.items() if k != "second"}

    def clip_view(clip: dict) -> dict:
        profile = config.load_profile()
        edit = clip["edit"]
        return {**without_second(clip), "captions": captions.captions(edit, profile),
                "censored": [w["start"] for w in captions.censor(edit["words"], profile, edit.get("censor"))[1]]}

    # ---------- system ----------
    @app.get("/api/health")
    def health():
        import yt_dlp

        free = shutil.disk_usage(config.DATA).free
        return {"version": __version__, "ytdlp": yt_dlp.version.__version__, "device": speech.device(), "free": free,
                "data": str(config.DATA), "can_notify": notify.possible(),
                "can_start": startup.possible(), "starts": startup.on(), "can_move": not config.FIXED}

    @app.get("/api/version")
    def version():
        now = news.look()
        now["tell"], news.tell = news.tell or None, {}
        return now

    @app.post("/api/version/look")
    def look_for_version():
        """Asks at once, because the streamer pressed the button."""
        now = news.look(now=True)
        if not news.reached:
            raise HTTPException(503, "no_news")
        return now

    @app.post("/api/folder", status_code=204)
    def open_data():
        show_folder(config.DATA)

    @app.put("/api/startup", status_code=204)
    def open_with_computer(body: Switch):
        if not startup.possible():
            raise HTTPException(409, "invalid")
        startup.switch(body.on)
        with config.LOCK:
            config.save_profile(config.load_profile().model_copy(update={"startup_asked": True}))

    @app.post("/api/quit", status_code=204)
    def quit():
        """For the setup and the uninstaller (clipchaser.iss), when ClipChaser is only open in the background."""
        if events.clients or occupied():
            raise HTTPException(409, "busy")
        app.state.end()

    @app.get("/api/report")
    def problem_report():
        return {"text": report.text(store)}

    # ---------- where everything is kept ----------
    picking = threading.Lock()

    @app.post("/api/place/pick")
    def pick_folder():
        """The page may not know a path, so the system asks for it. Empty: nothing was chosen."""
        if not picking.acquire(blocking=False):
            raise HTTPException(409, "busy")
        try:
            done = subprocess.run([sys.executable, "-m", "clipchaser.pick"], capture_output=True, creationflags=NO_WINDOW)
        finally:
            picking.release()
        if done.returncode:
            raise HTTPException(501, "no_picker")
        return {"path": done.stdout.decode("utf-8")}

    @app.get("/api/place")
    def moving():
        return {"progress": move.progress, "error": move.error}

    @app.post("/api/place/look")
    def look_at_place(body: PlaceIn):
        return place.look(body.path)

    @app.post("/api/place", status_code=202)
    async def move_data(body: PlaceIn):
        """Copies everything there, and starts ClipChaser again from the new folder. Then the old one is emptied."""
        if not move.hand_over:
            raise HTTPException(409, "place_failed")
        plan = await asyncio.to_thread(place.look, body.path)
        # no await from here on: nothing can begin to write in between
        if len(writing) > 1 or move.progress is not None or occupied():
            raise HTTPException(409, "update_waits")
        follower.pause()
        if worker.busy():  # the follower has just found a stream
            follow_again()
            raise HTTPException(409, "update_waits")
        place.start_moving(move, plan, follow_again)

    @app.post("/api/version", status_code=202)
    def install_version():
        """Ends ClipChaser and opens it again with the newest version, which is fetched first if it is not here yet."""
        now = news.look()
        if not now["one_click"]:
            raise HTTPException(409, "update_unknown")
        if at_work():
            raise HTTPException(409, "update_waits")
        if now["ready"] and news.progress is None:
            try:
                return news.install("window")
            except updates.UpdateError:  # the file is damaged or gone: fetch it again
                news.progress = None
        news.prepare(lambda: not at_work(), wanted=True)

    @app.post("/api/parts", status_code=202)
    def install_parts():
        """Tries again what the setup could not install."""
        if occupied():
            raise HTTPException(409, "update_waits")
        news.fix_parts()

    updating = threading.Lock()

    @app.post("/api/update")
    def update_ytdlp():
        """Stream sites change often; a newer yt-dlp is the usual fix. Takes effect after a restart."""
        if not updating.acquire(blocking=False):
            raise HTTPException(409, "busy")
        command = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"]
        home = Path(__file__).parents[2]
        uv = os.environ.get("UV") or shutil.which("uv", path=str(home / ".uv"))  # `uv run` sets UV
        if uv:  # in the lock file too, or the next setup would bring the old one back
            command = [uv, "sync", "--project", str(home / "engine"), "--cache-dir", str(home / ".uv" / "cache"),
                       "--no-dev", "--inexact", "--upgrade-package", "yt-dlp"]
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=300, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "downloader_failed") from None
        finally:
            updating.release()
        if done.returncode:
            log.warning("yt-dlp was not updated\n%s", done.stderr[-2000:])
            raise HTTPException(500, "downloader_failed")
        return {"ok": True}

    @app.get("/api/events")
    async def stream_events(request: Request):
        async def body():
            q: asyncio.Queue = asyncio.Queue()
            events.clients.add(q)  # not earlier: a client that is already gone never gets here, and would stay counted
            try:
                yield "retry: 1000\n\n"
                while not worker.closing and not await request.is_disconnected():
                    try:
                        event = await asyncio.wait_for(q.get(), 2)
                    except TimeoutError:
                        yield ": \n\n"
                        continue
                    if event is None:
                        return
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            finally:
                events.clients.discard(q)

        return PanelNews(body(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})

    # ---------- profile ----------
    @app.get("/api/profile")
    def get_profile(request: Request):
        config.first_run(request.headers.get("accept-language"))
        return profile_view()

    def profile_view():
        avatar = config.avatar_path()
        return {**config.load_profile().model_dump(), "censor_builtin": captions.SWEARS,
                "avatar": avatar.stat().st_mtime if avatar.exists() else None,
                "own_sound": config.sound_path().stat().st_mtime if config.sound_path().exists() else None}

    @app.put("/api/profile")
    def put_profile(profile: config.Profile):
        config.save_profile(profile)
        return profile_view()

    @app.post("/api/profile/dictionary")
    def add_fix(fix: config.Fix):
        """One more line, without sending the whole profile."""
        with config.LOCK:
            profile = config.load_profile()
            same = captions.fold(fix.heard or fix.write, profile.language)
            others = [f for f in profile.dictionary if captions.fold(f.heard or f.write, profile.language) != same]
            config.save_profile(config.Profile.model_validate({**profile.model_dump(), "dictionary": [*others, fix]}))
        return profile_view()

    @app.post("/api/profile/dictionary/apply")
    def apply_dictionary():
        """Correct the clips that already have captions. Returns how many changed."""
        profile, changed = config.load_profile(), 0
        for id in [c["id"] for c in store.list("clips")]:
            with store.lock:
                clip = store.get("clips", id)
                words = correct(clip["edit"]["words"], profile.dictionary, profile.language) if clip else []
                if not clip or words == clip["edit"]["words"]:
                    continue
                store.update("clips", id, edit={**clip["edit"], "words": words}, revision=clip["revision"] + 1)
            changed += 1
            events.publish({"type": "clip", "id": id, "stream_id": clip["stream_id"]})
        return {"changed": changed}

    @app.get("/api/profile/avatar")
    def get_avatar():
        if not config.avatar_path().exists():
            raise HTTPException(404, "gone")
        return FileResponse(config.avatar_path(), headers={"Cache-Control": "no-cache"})

    @app.put("/api/profile/avatar")
    async def put_avatar(request: Request):
        await asyncio.to_thread(save_avatar, await small_file(request))
        return profile_view()

    @app.get("/api/sounds/{name}")
    def get_sound(name: str):
        file = sound_file(name)
        if not file:
            raise HTTPException(404, "gone")
        return FileResponse(file, headers={"Cache-Control": "no-cache"})

    @app.put("/api/profile/sound")
    async def put_sound(request: Request):
        await asyncio.to_thread(save_sound, await small_file(request))
        return profile_view()

    @app.delete("/api/profile/sound")
    def delete_sound():
        config.sound_path().unlink(missing_ok=True)
        return profile_view()

    @app.delete("/api/profile/avatar")
    def delete_avatar():
        config.avatar_path().unlink(missing_ok=True)
        return profile_view()

    # ---------- portraits for the covers ----------
    @app.get("/api/faces")
    def list_faces():
        return cover.portraits()

    @app.get("/api/faces/{id}")
    def get_face(id: str):
        if id not in cover.portraits():
            raise HTTPException(404, "gone")
        return FileResponse(cover.folder() / f"{id}.png", headers={"Cache-Control": "max-age=86400"})

    @app.post("/api/faces", status_code=201)
    async def add_face(request: Request):
        return {"id": await asyncio.to_thread(cover.add_portrait, await small_file(request))}

    @app.delete("/api/faces/{id}", status_code=204)
    def delete_face(id: str):
        if id in cover.portraits():
            (cover.folder() / f"{id}.png").unlink(missing_ok=True)

    # ---------- fonts ----------
    @app.get("/api/fonts")
    def list_fonts():
        return fonts.every()

    @app.get("/api/fonts/{id}")
    def get_font(id: str):
        path = fonts.path_of(id)
        if not path:
            raise HTTPException(404, "gone")
        return FileResponse(path, media_type="font/ttf", headers={"Cache-Control": "max-age=86400"})

    @app.post("/api/fonts", status_code=201)
    async def add_font(request: Request):
        return {"id": await asyncio.to_thread(fonts.add, await small_file(request))}

    @app.delete("/api/fonts/{id}", status_code=204)
    def delete_font(id: str):
        fonts.remove(id)

    # ---------- speech models ----------
    @app.get("/api/models")
    def list_models():
        return models.every()

    @app.post("/api/models/{id}", status_code=202)
    def download_model(id: str):
        if id not in models.SIZES:
            raise HTTPException(404, "gone")
        if models.SIZES[id] * 1.1 > shutil.disk_usage(config.DATA).free:
            raise HTTPException(507, "disk_full")
        models.download(id)

    @app.delete("/api/models/{id}", status_code=204)
    def delete_model(id: str):
        """Stops a download, or deletes the files."""
        if id not in models.SIZES:
            raise HTTPException(404, "gone")
        if not models.cancel(id):
            if id == config.load_profile().model:
                raise HTTPException(409, "model_in_use")
            models.remove(id)

    # ---------- streams ----------
    def summary(stream: dict) -> dict:
        clips = store.list("clips", stream["id"])
        # the best picture we have: a kept clip, otherwise the strongest moment
        cover = max((c for c in clips if c["ready"]), key=lambda c: (c["state"] == "kept", c["score"] or 0), default=None)
        return {**{k: v for k, v in stream.items() if k != "file"}, "clips": len(clips), "cover": cover and cover["id"],
                "kept": sum(c["state"] == "kept" for c in clips), "rendered": sum(bool(c["output"]) for c in clips),
                "scan": next((t for t in reversed(store.list("tasks", stream["id"])) if t["kind"] == "scan"), None)}

    @app.get("/api/channel")
    def channel(url: Annotated[str, Query(max_length=200)]):
        return sources.list_channel(url)

    @app.get("/api/follow")
    def followed():
        return follower.now()

    @app.put("/api/follow")
    def follow(channel: NewStream):
        return follower.follow(channel.url)

    @app.delete("/api/follow", status_code=204)
    def unfollow():
        follower.stop()

    @app.get("/api/storage")
    def storage():
        return worker.disk()

    @app.delete("/api/storage/rejected", status_code=204)
    def empty_rejected():
        worker.empty_rejected()

    @app.get("/api/streams")
    def list_streams():
        return [summary(s) for s in reversed(store.list("streams"))]

    @app.post("/api/streams", status_code=201)
    def add_stream(new: NewStream, request: Request):
        config.first_run(request.headers.get("accept-language"))
        return summary(add_link(new.url))

    @app.put("/api/uploads", status_code=201)
    async def upload(request: Request, name: Annotated[str, Query(max_length=300)]):
        config.first_run(request.headers.get("accept-language"))
        suffix = Path(name).suffix.lower()
        if suffix not in VIDEO_TYPES:
            raise HTTPException(422, "bad_file")
        size = int(request.headers.get("content-length") or 0)
        if size > shutil.disk_usage(config.DATA).free - 2_000_000_000:
            raise HTTPException(507, "disk_full")
        stream = {"id": f"{time.time_ns():x}"[-12:], "platform": "file", "url": "", "title": Path(name).stem[:200], "channel": "",
                  "started": 0, "hype": []}
        path = worker.folder(stream["id"]) / f"source{suffix}"
        try:
            with path.open("wb") as f:
                async for chunk in request.stream():
                    await asyncio.to_thread(f.write, chunk)
            length = await asyncio.to_thread(duration_of, path)
        except BaseException:  # also a closed tab: no half files left behind
            shutil.rmtree(path.parent, ignore_errors=True)
            raise
        store.add("streams", {**stream, "file": str(path), "duration": int(length)})
        worker.enqueue("scan", stream["id"])
        return summary(need("streams", stream["id"]))

    @app.post("/api/sample", status_code=201)
    def add_sample(request: Request):
        """Two minutes of a made-up stream, to try everything without a link."""
        config.first_run(request.headers.get("accept-language"))
        known = next((s for s in store.list("streams") if s.get("sample")), None)
        if known:
            return summary(known)
        id = f"{time.time_ns():x}"[-12:]
        folder = worker.folder(id)
        for name in ("video.mp4", "chat.jsonl", "words.json"):
            shutil.copyfile(config.ASSETS / "sample" / name, folder / name)
        file = folder / "video.mp4"
        stream = store.add("streams", {"id": id, "platform": "file", "url": "", "title": "Demo", "channel": "ClipChaser",
                                       "started": 0, "hype": [], "file": str(file), "duration": int(duration_of(file)),
                                       "sample": True})
        worker.enqueue("scan", id)
        return summary(stream)

    @app.get("/api/streams/{id}")
    def get_stream(id: str):
        stream = need("streams", id)
        clips = sorted(store.list("clips", id), key=lambda c: c["start"])
        return {**summary(stream), "items": [without_second(c) for c in clips],
                "tasks": store.list("tasks", id)}

    @app.post("/api/streams/{id}/scan", status_code=202)
    def rescan(id: str):
        need("streams", id)
        return worker.enqueue("scan", id)

    @app.post("/api/streams/{id}/render", status_code=202)
    def render_kept(id: str):
        """Every kept clip whose video is missing or older than its last edit."""
        need("streams", id)
        busy = {t["clip_id"] for t in store.list("tasks", id) if t["kind"] == "render" and t["state"] in ("queued", "running")}
        return [worker.enqueue("render", id, c["id"]) for c in sorted(store.list("clips", id), key=lambda c: c["start"])
                if c["state"] == "kept" and c["ready"] and c["id"] not in busy
                and (not c["output"] or c["output"]["revision"] != c["revision"])]

    def save_videos(stream: dict, clips: list[dict]) -> Path:
        """Finished videos with their covers into one folder: the window would ask for a place for every file."""
        out = user_downloads_path() / "ClipChaser" / (clean(stream["title"]) or stream["id"])
        out.mkdir(parents=True, exist_ok=True)
        for clip in sorted(clips, key=lambda c: c["start"]):
            source = config.DATA / "streams" / stream["id"] / clip["id"]
            for file in ("clip.mp4", "cover.jpg"):
                if (source / file).exists():
                    copy_beside(source / file, out, file_name(clip))
        return out

    @app.post("/api/streams/{id}/save")
    def save_finished(id: str):
        stream = need("streams", id)
        done = [c for c in store.list("clips", id) if c["state"] == "kept" and c["output"]]
        out = save_videos(stream, done)
        show_folder(out)
        return {"folder": str(out), "saved": len(done)}

    @app.delete("/api/streams/{id}", status_code=204)
    def delete_stream(id: str):
        need("streams", id)
        worker.cancel_stream(id)
        store.remove_stream(id)
        folder = config.DATA / "streams" / id
        shutil.rmtree(folder, ignore_errors=True)
        if folder.exists():  # Windows keeps a video that is still being shown: the next start deletes it
            (folder / DELETED).touch()
        events.publish({"type": "stream", "id": id})

    @app.post("/api/streams/{id}/clips", status_code=201)
    def add_clip(id: str, new: NewClip):
        stream = need("streams", id)
        if new.end > stream["duration"]:
            raise HTTPException(422, "clip_length")
        return worker.add_clip(stream, new.start, new.end, None, [])

    # ---------- finished videos ----------
    def finished() -> list[dict]:
        done = [c for c in store.list("clips") if c["output"] and c["state"] != "rejected"]
        return sorted(done, key=lambda c: c["output"]["at"], reverse=True)

    @app.get("/api/videos")
    def list_videos():
        """The finished videos of every stream, newest first."""
        titles = {s["id"]: s["title"] for s in store.list("streams")}
        return [{"id": c["id"], "stream_id": c["stream_id"], "stream": titles.get(c["stream_id"], ""), "start": c["start"],
                 "title": c["title"] or " ".join(c["edit"]["hook"].split()), "output": c["output"], "revision": c["revision"],
                 "cover_at": c.get("cover_at"), "shared_at": c.get("shared_at")} for c in finished()]

    @app.post("/api/videos/save")
    def save_unshared():
        """Everything that is not shared yet, in a folder for each stream."""
        waiting = [c for c in finished() if not c.get("shared_at")]
        folders = [save_videos(stream, clips) for stream in store.list("streams")
                   if (clips := [c for c in waiting if c["stream_id"] == stream["id"]])]
        if not folders:
            raise HTTPException(404, "gone")
        out = folders[0] if len(folders) == 1 else folders[0].parent
        show_folder(out)
        return {"folder": str(out), "saved": len(waiting)}

    # ---------- clips ----------

    @app.get("/api/clips/{id}")
    def get_clip(id: str):
        clip = need("clips", id)
        return {**clip_view(clip), "tasks": [t for t in store.list("tasks", clip["stream_id"]) if t["clip_id"] == id]}

    @app.patch("/api/clips/{id}")
    def patch_clip(id: str, patch: ClipPatch):
        with store.lock:
            clip = need("clips", id)
            fields = patch.model_dump(exclude_none=True, exclude={"edit", "shared"})
            if "description" in patch.model_fields_set:
                fields["description"] = patch.description
            if patch.shared is not None:
                fields["shared_at"] = time.time() if patch.shared else None
            if patch.state:
                fields |= {"reason": patch.reason, "auto": False}  # now it is the streamer's own decision
            if patch.edit:
                if not clip["ready"] or patch.edit.end > clip["src_length"] + 0.1:
                    raise HTTPException(422, "clip_length")
                edit = patch.edit.model_dump(mode="json")
                if sum(b - a for a, b in captions.kept_parts(edit)) < MIN_CLIP - HAIR:
                    raise HTTPException(422, "clip_length")
                before = {**new_edit(0, 0), **clip["edit"], "words": [{"censor": None, **w} for w in clip["edit"]["words"]]}
                if edit != before:
                    fields |= {"edit": edit, "revision": clip["revision"] + 1}
                    if clip.get("problems") is not None:  # what was put right goes away
                        stream = store.get("streams", clip["stream_id"])
                        fields["problems"] = review.problems({**clip, **fields}, config.load_profile(), review.has_chat(stream))
            clip = store.update("clips", id, **fields)
        if patch.state == "kept" and clip["ready"] and not clip["transcribed"]:
            busy = [t for t in store.list("tasks", clip["stream_id"])
                    if t["clip_id"] == id and t["kind"] == "transcribe" and t["state"] in ("queued", "running")]
            if not busy:
                worker.enqueue("transcribe", clip["stream_id"], id)
        events.publish({"type": "clip", "id": id, "stream_id": clip["stream_id"]})
        return clip_view(clip)

    @app.post("/api/clips/{id}/copy", status_code=201)
    def copy_clip(id: str):
        clip = need("clips", id)
        if not clip["ready"]:
            raise HTTPException(409, "not_ready")
        return worker.copy_clip(clip)

    @app.post("/api/clips/{id}/{kind}", status_code=202)
    def run_clip(id: str, kind: Literal["fetch", "transcribe", "render"]):
        clip = need("clips", id)
        if kind != "fetch" and not clip["ready"]:
            raise HTTPException(409, "not_ready")
        return worker.enqueue(kind, clip["stream_id"], id)

    def clip_file(id: str, name: str) -> Path:
        clip = need("clips", id)
        path = config.DATA / "streams" / clip["stream_id"] / id / name
        if not path.exists():
            raise HTTPException(404, "gone")
        return path

    @app.get("/api/clips/{id}/video")
    def clip_video(id: str):
        return FileResponse(clip_file(id, "src.mp4"), media_type="video/mp4")

    @app.get("/api/clips/{id}/poster")
    def clip_poster(id: str):
        return FileResponse(clip_file(id, "poster.jpg"), media_type="image/jpeg")

    def file_name(clip: dict) -> str:
        return clean(clip["title"] or clip["edit"]["hook"]) or f"clip-{clip['start']}"

    @app.get("/api/clips/{id}/cover")
    def clip_cover(id: str, download: bool = False, last: bool = False):
        """`last`: as it was made last, for a page with many of them."""
        clip = need("clips", id)
        if not clip["ready"]:
            raise HTTPException(409, "not_ready")
        if not clip.get("cover_at") or (not last and clip.get("cover_revision") != clip["revision"]):
            worker.make_cover(id, Context(), again=False)
        return FileResponse(clip_file(id, "cover.jpg"), media_type="image/jpeg", headers={"Cache-Control": "no-cache"},
                            filename=f"{file_name(clip)}.jpg" if download else None)

    @app.put("/api/clips/{id}/cover")
    def choose_cover(id: str, chosen: CoverIn):
        clip = need("clips", id)
        if not clip["ready"]:
            raise HTTPException(409, "not_ready")
        if max(chosen.at or 0, chosen.look or 0) > clip["src_length"]:
            raise HTTPException(422, "clip_length")
        store.update("clips", id, cover=chosen.model_dump())
        worker.make_cover(id, Context())
        return clip_view(need("clips", id))

    @app.get("/api/clips/{id}/output")
    def clip_output(id: str, download: bool = False):
        path = clip_file(id, "clip.mp4")
        name = file_name(need("clips", id))
        return FileResponse(path, media_type="video/mp4", filename=f"{name}.mp4" if download else None,
                            headers={"Cache-Control": "no-cache"})

    @app.post("/api/tasks/{id}/cancel", status_code=204)
    def cancel_task(id: str):
        need("tasks", id)
        worker.cancel(id)

    @app.get("/api/{rest:path}", include_in_schema=False)
    def unknown(rest: str):
        raise HTTPException(404, "gone")

    if config.WEB.exists():
        app.mount("/assets", StaticFiles(directory=config.WEB / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def page(path: str):
            with contextlib.suppress(OSError, ValueError):  # no system has a file with such a name
                file = (config.WEB / path).resolve()
                if path and file.is_file() and file.is_relative_to(config.WEB.resolve()):
                    return FileResponse(file)
            return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def clean(name: str) -> str:
    """A name that every system takes for a file or a folder."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name)[:80].strip(" .")


def copy_beside(source: Path, folder: Path, name: str) -> None:
    """Never over another file: a second one with this name gets a number. The same file is not copied twice."""
    n, target = 1, folder / f"{name}{source.suffix}"
    while target.exists():
        if filecmp.cmp(source, target):  # size and time: copy2 keeps both
            return
        n += 1
        target = folder / f"{name} ({n}){source.suffix}"
    shutil.copy2(source, target)


def show_folder(folder: Path) -> None:
    if sys.platform == "win32":
        os.startfile(folder)
    else:
        with contextlib.suppress(OSError):  # a server without a desktop
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


async def small_file(request: Request) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > 8_000_000:
            raise HTTPException(413, "too_large")
    return bytes(body)


def save_avatar(data: bytes) -> None:
    """Store any uploaded picture as a round 248 px PNG, which the outro lays over the video."""
    import cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        raise MediaError("bad_image")
    h, w = image.shape[:2]
    side = min(h, w)
    image = image[(h - side) // 2:(h + side) // 2, (w - side) // 2:(w + side) // 2]
    image = cv2.cvtColor(cv2.resize(image, (248, 248), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2BGRA)
    mask = np.zeros((248, 248), np.uint8)
    cv2.circle(mask, (124, 124), 123, 255, -1, cv2.LINE_AA)
    image[:, :, 3] = mask
    ok, png = cv2.imencode(".png", image)
    if not ok:
        raise MediaError("bad_image")
    config.avatar_path().write_bytes(png.tobytes())
