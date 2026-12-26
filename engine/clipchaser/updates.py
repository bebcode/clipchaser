"""Newer versions of ClipChaser: looks on GitHub, and hands over to the setup program when the streamer asks for it."""

import ctypes
import hashlib
import json
import logging
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import __version__, config

LATEST = "https://api.github.com/repos/bebcode/clipchaser/releases/latest"
PAGE = "https://github.com/bebcode/clipchaser/releases/latest"
FILES = "https://github.com/bebcode/clipchaser/releases/download/"
SETUP = "ClipChaser-Setup.exe"
AGAIN, RETRY = 6 * 3600, 600  # seconds until the next look, and after one that failed
HOME = Path(__file__).parents[2]

log = logging.getLogger(__name__)


def number(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split("."))) if re.fullmatch(r"\d+(\.\d+)*", version) else ()


def latest() -> dict:
    """{"version", "setup", "sha256"} of the newest release. The last two are empty when it cannot be installed from here."""
    asked = urllib.request.Request(LATEST, headers={"User-Agent": "ClipChaser", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(asked, timeout=10) as answer:
        release = json.load(answer)
    file = next((a for a in release["assets"] if a["name"] == SETUP), {})
    url, digest = file.get("browser_download_url") or "", file.get("digest") or ""
    safe = url.startswith(FILES) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    return {"version": release["tag_name"].removeprefix("v"), "setup": url if safe else "",
            "sha256": digest.removeprefix("sha256:") if safe else ""}


def installed() -> bool:
    """Put here by the setup program, which can then also renew it. A copy from the zip or the source cannot."""
    return sys.platform == "win32" and (HOME / "unins000.exe").exists()


class Updates:
    def __init__(self):
        self.folder = config.DATA / "update"
        self.hand_over = None  # __main__ ends the program with this, and starts the setup
        self.lock = threading.Lock()
        self.found: dict = {}
        self.next = 0.0
        self.reached = False
        self.progress: float | None = None
        self.failed = False
        shutil.rmtree(self.folder, ignore_errors=True)  # of the last update

    def look(self, now: bool = False) -> dict:
        with self.lock:
            if now or time.monotonic() >= self.next:
                self.next = time.monotonic() + RETRY
                try:
                    self.found = latest()
                    self.next += AGAIN - RETRY
                    self.reached = True
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:  # offline: everything else goes on
                    log.info("no news about versions: %r", e)
                    self.reached = False
        new = number(self.found.get("version", "")) > number(__version__)
        return {"current": __version__, "newest": self.found["version"] if new else None, "page": PAGE,
                "one_click": bool(new and self.found["setup"] and self.hand_over and installed()),
                "progress": self.progress, "failed": self.failed}

    def start(self) -> bool:
        """False when an update is already on its way."""
        with self.lock:
            if self.progress is not None:
                return False
            self.progress, self.failed = 0.0, False
        threading.Thread(target=self._run, daemon=True).start()
        return True

    def _run(self) -> None:
        try:
            self.hand_over(self._download())
        except Exception:
            log.exception("the update failed")
            self.progress, self.failed = None, True

    def _download(self) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        out, seen, size = self.folder / SETUP, hashlib.sha256(), 0
        asked = urllib.request.Request(self.found["setup"], headers={"User-Agent": "ClipChaser"})
        with urllib.request.urlopen(asked, timeout=30) as answer, out.open("wb") as file:
            total = int(answer.headers.get("Content-Length") or 0)
            while chunk := answer.read(1 << 18):
                file.write(chunk)
                seen.update(chunk)
                size += len(chunk)
                self.progress = min(size / total, 1) if total else 0.0
        if seen.hexdigest() != self.found["sha256"]:
            out.unlink()
            raise ValueError("not the file that was released")
        return out


def close_window() -> None:
    """Ends our window: the setup cannot replace files that it still uses."""
    from ctypes import wintypes

    from .window import find

    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    user32 = ctypes.WinDLL("user32")
    if window := find():
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        process = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE
        user32.PostMessageW(window, 0x10, 0, 0)  # WM_CLOSE
        if process:
            kernel.WaitForSingleObject(process, 10_000)
            kernel.CloseHandle(process)


def run_setup(setup: Path) -> None:
    """/SILENT shows how far it is and asks nothing. /REOPEN is ours: clipchaser.iss starts ClipChaser again."""
    close_window()
    subprocess.Popen([str(setup), "/SILENT", "/NORESTART", "/REOPEN=1"])
