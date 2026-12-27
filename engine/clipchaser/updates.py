"""Newer versions of ClipChaser. They are fetched and tried out while ClipChaser is in use, and installed without a window:
when the streamer asks for it, when ClipChaser is closed, or when it only waits in the background."""

import ctypes
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path

from . import __version__, config
from .media import NO_WINDOW

LATEST = "https://api.github.com/repos/bebcode/clipchaser/releases/latest"
PAGE = "https://github.com/bebcode/clipchaser/releases/latest"
FILES = "https://github.com/bebcode/clipchaser/releases/download/"
UPDATER = "update.exe"  # in the zip of the release: the setup program without the files, which it takes from beside it
AGAIN, RETRY = 6 * 3600, 600  # seconds until the next look, and after one that failed
QUIET = 10  # minutes without a window and without work, before an update is installed in the background
HOME = Path(__file__).parents[2]
PARTS = HOME / ".uv"
NEXT = PARTS / "next"
# what the setup and ClipChaser.bat leave for us
MARK, DONE, GIVEN_UP = "update.txt", "updated.txt", "update-failed.txt"
TROUBLE, SETUP_LOG = "setup.code", "setup.log"
CODES = {401: "setup_connection", 402: "setup_disk", 403: "setup_locked", 404: "setup_unknown", 405: "setup_gpu"}

log = logging.getLogger(__name__)


class UpdateError(Exception):
    pass


def number(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split("."))) if re.fullmatch(r"\d+(\.\d+)*", version) else ()


def latest() -> dict:
    """{"version", "files"} of the newest release. files: name -> (address, SHA-256), only what can be trusted."""
    asked = urllib.request.Request(LATEST, headers={"User-Agent": "ClipChaser", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(asked, timeout=10) as answer:
        release = json.load(answer)
    version, files = release["tag_name"].removeprefix("v"), {}
    for asset in release["assets"]:
        url, digest = asset.get("browser_download_url") or "", asset.get("digest") or ""
        if url.startswith(FILES) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            files[asset["name"]] = url, digest.removeprefix("sha256:")
    return {"version": version, "files": files}


def installed() -> bool:
    """Put here by the setup program, which can then also renew it. A copy from the zip or the source cannot."""
    return sys.platform == "win32" and (HOME / "unins000.exe").exists()


def _read(name: str) -> str:
    try:
        return (HOME / "engine" / name).read_text("utf-8", "replace").strip()
    except OSError:
        return ""


def _forget(name: str) -> None:
    (HOME / "engine" / name).unlink(missing_ok=True)


def missing_parts() -> str | None:
    """What the last run of ClipChaser.bat could not install, as an error code."""
    code = _read(TROUBLE)
    return CODES.get(int(code), "setup_unknown") if code.isdecimal() else None


def install_parts(home: Path = HOME) -> None:
    """Runs ClipChaser.bat --setup in this folder. The downloads are always kept in the installed program."""
    command = f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c ""{home / "ClipChaser.bat"}" --setup"'
    try:
        code = subprocess.run(command, env={**os.environ, "CLIPCHASER_PARTS": str(PARTS)}, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW,
                              timeout=3600).returncode
    except subprocess.TimeoutExpired:
        raise UpdateError("setup_connection") from None
    if code:
        said = home / "engine" / SETUP_LOG
        log.warning("the parts were not installed (%s)\n%s", code,
                    said.read_text("utf-8", "replace")[-4000:] if said.exists() else "")
        raise UpdateError(CODES.get(code, "setup_unknown"))


class Updates:
    def __init__(self):
        self.hand_over: Callable | None = None  # __main__ ends the program with this, and starts the updater
        self.repair: Callable | None = None  # __main__ ends the program, and ClipChaser.bat installs what is missing
        self.lock = threading.Lock()
        self.found: dict = {}
        self.next = 0.0
        self.reached = False
        self.progress: float | None = None
        self.ready = ""  # the version that is fetched, tried out and only has to be installed
        self.wanted = False  # the streamer waits for it
        self.error = ""
        self.pause = 0.0  # after an error nothing is fetched again by itself until then
        self.fixing = False
        self.closing = threading.Event()
        self.tell: dict = {}  # said once, by the first panel that asks
        shutil.rmtree(config.DATA / "update", ignore_errors=True)  # where 1.2.1 to 1.2.4 put the setup program
        self._after_setup()

    def _after_setup(self) -> None:
        """The setup turns MARK into DONE when everything is in place. A MARK that is still here: it did not finish."""
        if _read(DONE):
            self.tell = {"updated": __version__}
            for name in (MARK, DONE, GIVEN_UP):
                _forget(name)
        elif version := _read(MARK):
            log.warning("version %s was not installed", version)
            self.error, self.tell = "update_install", {"error": "update_install"}
            (HOME / "engine" / MARK).replace(HOME / "engine" / GIVEN_UP)

    def look(self, now: bool = False) -> dict:
        with self.lock:
            if config.STORE:  # the Store keeps it up to date
                self.reached = True
            elif now or time.monotonic() >= self.next:
                self.next = time.monotonic() + RETRY
                try:
                    try:
                        self.found = latest()
                    except OSError:  # the first connection of a while can time out, the next one gets through
                        self.found = latest()
                    self.next += AGAIN - RETRY
                    self.reached = True
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:  # offline: everything else goes on
                    log.info("no news about versions: %r", e)
                    self.reached = False
        version, files = self.found.get("version", ""), self.found.get("files", {})
        new = number(version) > number(__version__)
        if self.reached and not new and self.progress is None and NEXT.exists():
            shutil.rmtree(NEXT, ignore_errors=True)  # of the last update
        return {"current": __version__, "newest": version if new else None, "page": PAGE,
                "store": bool(config.STORE), "own": bool(self.hand_over and installed()),
                "one_click": bool(new and f"ClipChaser-{version}.zip" in files and self.hand_over and installed()),
                "progress": self.progress, "ready": bool(new and self.ready == version), "wanted": self.wanted,
                "error": self.error or None, "parts": missing_parts(), "fixing": self.fixing}

    # ---------- fetching ----------
    def prepare(self, idle: Callable[[], bool], wanted: bool = False) -> None:
        """Fetches the newest version and tries it out next to this one, which stays in use. `wanted`: then installs it."""
        with self.lock:
            self.wanted = self.wanted or wanted
            if self.progress is not None:
                return
            self.progress, self.error = 0.0, ""
        threading.Thread(target=self._prepare, args=(idle,), daemon=True, name="clipchaser-update").start()

    def _prepare(self, idle: Callable[[], bool]) -> None:
        version = self.found["version"]
        try:
            shutil.rmtree(NEXT, ignore_errors=True)
            self._try_out(self._download(f"ClipChaser-{version}.zip"))
            self.ready = version
            if self.wanted and idle():  # otherwise something has begun meanwhile: it is offered again
                return self.install("window")
        except Exception as e:
            self.error = _reason(e)
            self.pause = time.monotonic() + AGAIN
            if self.wanted:
                self.tell = {"error": self.error}
            log.exception("the update failed: %s", self.error)
        self.progress, self.wanted = None, False

    def _download(self, name: str) -> Path:
        """The program itself, about 15 MB. The large parts are not in it: uv gets those that have changed."""
        (url, sha256), out = self.found["files"][name], NEXT / name
        NEXT.mkdir(parents=True, exist_ok=True)
        size, seen = 0, hashlib.sha256()
        asked = urllib.request.Request(url, headers={"User-Agent": "ClipChaser"})
        with urllib.request.urlopen(asked, timeout=30) as answer, out.open("wb") as file:
            total = int(answer.headers.get("Content-Length") or 0)
            while chunk := answer.read(1 << 18):
                file.write(chunk)
                seen.update(chunk)
                size += len(chunk)
                self.progress = 0.7 * min(size / total, 1) if total else 0.0
        if seen.hexdigest() != sha256:
            out.unlink()
            raise UpdateError("update_file")
        return out

    def _try_out(self, program: Path) -> None:
        """Installs the new version in a folder of its own and loads it. What it needs is then here, so the setup is short,
        and a version that does not run on this computer never replaces one that does."""
        home = NEXT / "ClipChaser"
        with zipfile.ZipFile(program) as z:
            z.extractall(NEXT)
        program.unlink()
        if not (home / UPDATER).exists():
            raise UpdateError("update_file")
        try:
            install_parts(home)
            self.progress = 0.95
            python = home / "engine" / ".venv" / "Scripts" / "python.exe"
            run = subprocess.run([python, "-c", "import clipchaser.api"], cwd=home, stdin=subprocess.DEVNULL,
                                 capture_output=True, creationflags=NO_WINDOW, timeout=180)
            if run.returncode:
                log.warning("the new version does not load\n%s", run.stderr.decode("utf-8", "replace")[-2000:])
                raise UpdateError("update_trial")
        except subprocess.TimeoutExpired:
            raise UpdateError("update_trial") from None
        shutil.rmtree(home / "engine" / ".venv", ignore_errors=True)

    # ---------- installing ----------
    def install(self, reopen: str) -> None:
        """Ends ClipChaser and starts the setup. `reopen`: "window", "background", or "" to stay closed."""
        self.progress = 1.0
        self.hand_over(self.begin(), reopen)

    def begin(self) -> Path:
        """What installs the version that is ready. From here on a start without DONE is a failure."""
        updater = NEXT / "ClipChaser" / UPDATER
        if not updater.exists():
            self.ready = ""
            raise UpdateError("update_file")
        (HOME / "engine" / MARK).write_text(self.ready, "utf-8")
        return updater

    def watch(self, wanted: Callable[[], bool], idle: Callable[[], bool], unseen: Callable[[], bool]) -> None:
        """Keeps ClipChaser up to date by itself, as long as `wanted`. Never during work, never in front of the streamer."""
        quiet = 0
        while not self.closing.wait(60):
            try:
                if not wanted():
                    continue
                news = self.look()
                if not news["one_click"] or self.found["version"] == _read(GIVEN_UP):  # that one only on request
                    continue
                if not news["ready"]:
                    if idle() and time.monotonic() >= self.pause:
                        self.prepare(idle)
                    continue
                quiet = quiet + 1 if unseen() else 0
                if quiet >= QUIET:
                    return self.install("background")
            except Exception:  # ClipChaser itself goes on
                quiet, self.progress = 0, None
                log.exception("could not keep ClipChaser up to date")

    def fix_parts(self) -> None:
        """Once more what the setup could not install. The files for the NVIDIA card can come while ClipChaser is open."""
        if missing_parts() != "setup_gpu" and self.repair:
            return self.repair()
        with self.lock:
            if self.fixing:
                return
            self.fixing = True

        def run():
            try:
                install_parts()
                self.tell = {"fixed": True}
            except Exception as e:
                log.exception("the parts are still missing")
                self.tell = {"error": _reason(e)}
            self.fixing = False

        threading.Thread(target=run, daemon=True, name="clipchaser-parts").start()


def _reason(e: Exception) -> str:
    if isinstance(e, UpdateError):
        return str(e)
    if isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", None) in (39, 112)):
        return "disk_full"
    # an address that cannot be opened, a connection that is lost: OSError too, but without a file
    if isinstance(e, OSError) and not e.filename:
        return "update_download"
    return "update_unknown"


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


def run_setup(updater: Path, reopen: str) -> None:
    """Without any window. REOPEN and HOME are ours: clipchaser.iss starts ClipChaser again, also when it could not install."""
    close_window()
    try:
        subprocess.Popen([str(updater), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={HOME}",
                          f"/REOPEN={reopen or 0}", f"/HOME={HOME}"])
    except OSError:  # an antivirus program, for example: MARK tells the next start
        log.exception("the setup did not start")
        if reopen:
            from .place import again
            again()
