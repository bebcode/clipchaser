"""The speech models the streamer can choose from: which are on this computer, and downloading more."""

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from .media import NO_WINDOW, MediaError

SIZES = {"small": 486_000_000, "medium": 1_530_000_000, "large-v3-turbo": 1_620_000_000, "large-v3": 3_090_000_000}  # bytes

_running: dict[str, subprocess.Popen] = {}
_failed: set[str] = set()
_lock = threading.Lock()


def folder(id: str) -> Path:
    from faster_whisper.utils import _MODELS
    from huggingface_hub.constants import HF_HUB_CACHE

    return Path(HF_HUB_CACHE) / f"models--{_MODELS[id].replace('/', '--')}"


def here(id: str) -> bool:
    return any(folder(id).glob("snapshots/*/model.bin"))  # appears when its download is complete


def every() -> list[dict]:
    out = []
    for id, size in SIZES.items():
        process = _running.get(id)
        if process and process.poll() is not None:
            with _lock:
                if _running.pop(id, None) and process.returncode:
                    _failed.add(id)
            process = None
        progress = None
        if process:
            blobs = folder(id) / "blobs"
            got = sum(f.stat().st_size for f in blobs.glob("*")) if blobs.exists() else 0
            progress = min(0.99, got / size)
        out.append({"id": id, "size": size, "here": here(id), "progress": progress, "failed": id in _failed})
    return out


def download(id: str) -> None:
    """In a process of its own, so it can be stopped. The next try continues where it was."""
    with _lock:
        if id in _running and _running[id].poll() is None:
            return
        _failed.discard(id)
        # the plain download grows a file that shows the progress
        env = {**os.environ, "HF_HUB_DISABLE_XET": "1", "HF_HUB_DISABLE_PROGRESS_BARS": "1"}
        _running[id] = subprocess.Popen(
            [sys.executable, "-c", "import sys; from faster_whisper import download_model; download_model(sys.argv[1])", id],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)


def cancel(id: str) -> bool:
    with _lock:
        process = _running.pop(id, None)
    if not process or process.poll() is not None:
        return False
    process.kill()
    process.wait()
    return True


def close() -> None:
    for id in list(_running):
        cancel(id)


def remove(id: str) -> None:
    if folder(id).exists():
        try:
            shutil.rmtree(folder(id))
        except OSError:  # Windows does not delete a file that is loaded
            raise MediaError("model_in_use") from None
