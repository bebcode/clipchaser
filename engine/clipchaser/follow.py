"""While ClipChaser is open: look for new streams of one channel, so their clips are ready when the streamer sits down."""

import json
import logging
import threading
import time
from collections.abc import Callable

from . import config, sources

EVERY = 1800  # seconds
SETTLED = 600  # after its end, because Twitch lists a stream that is still running
MOST = 3  # after a long holiday not everything at once


class Follower:
    def __init__(self, add: Callable[[dict], None]):
        self.add = add
        self.path = config.DATA / "follow.json"
        self.lock = threading.Lock()
        self.closing = threading.Event()

    def now(self) -> dict | None:
        try:
            return json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def follow(self, url: str) -> dict:
        """From now on: what is already there can be picked by hand."""
        videos = sources.list_channel(url)
        channel = {"channel": sources.channel_name(url), "since": max((v["started"] for v in videos), default=time.time())}
        with self.lock:
            self._save(channel)
        return channel

    def stop(self) -> None:
        with self.lock:
            self.path.unlink(missing_ok=True)

    def check(self) -> None:
        channel = self.now()
        if not channel:
            return
        try:
            videos = sources.list_channel(channel["channel"])
        except sources.SourceError:  # offline, or the site is busy: the next round tries again
            return
        done = time.time() - SETTLED
        new = sorted((v for v in videos if v["started"] > channel["since"] and v["started"] + v["duration"] < done),
                     key=lambda v: v["started"])
        with self.lock:
            # stopped, or another channel, or the data is being moved, while the site was asked
            if not new or self.now() != channel or self.closing.is_set():
                return
            self._save({**channel, "since": new[-1]["started"]})
            for video in new[-MOST:]:
                self.add(video)

    def _save(self, channel: dict) -> None:
        part = self.path.with_suffix(".part")
        part.write_text(json.dumps(channel), "utf-8")
        part.replace(self.path)

    def pause(self) -> None:
        """After this nothing is added any more, until start()."""
        with self.lock:
            self.closing.set()

    def start(self) -> None:
        self.closing = closing = threading.Event()

        def loop():
            while not closing.is_set():
                try:
                    self.check()
                except Exception:  # an answer nobody expected must not end the following
                    logging.getLogger("clipchaser").exception("could not look for new streams")
                closing.wait(EVERY)

        threading.Thread(target=loop, daemon=True, name="clipchaser-follow").start()
