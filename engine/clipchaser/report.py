"""What the streamer can send us when something goes wrong. Only text, shown before it is sent; nothing leaves by itself."""

import platform
import re
import sys
from pathlib import Path

from . import __version__, config, speech, updates
from .store import Store

LINES, SIZE = 80, 60_000


def private(text: str) -> str:
    """Without the name of the user, and without addresses: a link says which stream it was."""
    text = re.sub(r"https?://[^\s'\"<>)]+", "<link>", text)
    home = str(Path.home())
    for form in (home.replace("\\", "\\\\"), home, home.replace("\\", "/")):
        if len(form) > 3:
            text = re.sub(re.escape(form), "~", text, flags=re.IGNORECASE)
    return re.sub(r"(?i)([a-z]:[\\/]+users[\\/]+|/home/|/users/)[^\\/\s'\"]+", r"\1<user>", text)


def _log() -> str:
    try:
        with (config.BASE / "clipchaser.log").open("rb") as file:
            file.seek(0, 2)
            file.seek(max(file.tell() - SIZE, 0))
            return "\n".join(file.read().decode("utf-8", "replace").splitlines()[-LINES:])
    except OSError:
        return ""


def text(store: Store) -> str:
    import yt_dlp

    failed = [t for t in store.list("tasks") if t["state"] == "failed"][-10:]
    parts = [f"ClipChaser {__version__} · yt-dlp {yt_dlp.version.__version__}",
             f"{platform.system()} {platform.release()} {platform.version()} · Python {platform.python_version()}",
             f"{speech.device() or 'no graphics card'} · {'window' if '--app' in sys.argv else 'browser'}"]
    if failed:
        parts += ["", *(f"{t['kind']}: {t['error']}" for t in failed)]
    if missing := updates.missing_parts():
        parts += ["", f"setup: {missing}", updates._read(updates.SETUP_LOG)[-4000:]]
    if log := _log():
        parts += ["", log]
    return private("\n".join(parts))
