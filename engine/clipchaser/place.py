"""Where the streams, clips and settings are kept, and moving them to another folder or disk.

The folder that was chosen stands in the first line of location.txt in the usual folder (config.py reads it). While the old
folder still has to be emptied, it stands in the second line. The copy is complete before anything is deleted.
"""

import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing, suppress
from pathlib import Path

from . import config
from .store import Store

DB = "clipchaser.db"
FOLDER = "ClipChaser"  # made in the folder that was chosen: nothing else is in it, so it can be removed as a whole
PART = "ClipChaser.moving"
# belongs to the program on this computer, not to the streamer's data; the copy of the database is made by SQLite
STAYS = {"window", "update", "clipchaser.log", config.LOCATION, f"{DB}-wal", f"{DB}-shm", f"{DB}-journal"}
SPARE = 1_000_000_000

log = logging.getLogger("clipchaser")


class PlaceError(Exception):
    pass


def _items(folder: Path) -> list[Path]:
    return [p for p in folder.iterdir() if p.name not in STAYS]


def _files(folder: Path) -> list[Path]:
    return [f for p in _items(folder) for f in ([p] if p.is_file() else p.rglob("*")) if f.is_file()]


def look(chosen: str) -> dict:
    """What would happen with this folder. "there": it already has streams of ClipChaser, which are opened as they are."""
    if config.FIXED:
        raise PlaceError("place_fixed")
    folder = Path(chosen.strip().strip('"'))
    if not folder.is_absolute() or not folder.is_dir():
        raise PlaceError("place_missing")
    folder, now = folder.resolve(), config.DATA.resolve()
    for there in (folder, folder / FOLDER):
        if (there / DB).is_file():
            if there == now:
                raise PlaceError("place_same")
            return {"target": str(there), "there": True, "need": 0, "free": 0}
    target = folder / FOLDER
    program = Path(__file__).parents[2].resolve()  # an update or the uninstaller would empty it
    if target.is_relative_to(now) or target.is_relative_to(program):
        raise PlaceError("place_inside")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise PlaceError("place_taken")
    need, free = sum(f.stat().st_size for f in _files(now)), shutil.disk_usage(folder).free
    if free < need + SPARE:
        raise PlaceError("disk_full")
    return {"target": str(target), "there": False, "need": need, "free": free}


def _write(*lines: Path) -> None:
    config.BASE.mkdir(parents=True, exist_ok=True)
    part = config.BASE / f"{config.LOCATION}.part"
    part.write_text("\n".join(map(str, lines)), "utf-8-sig")  # with a mark, so that the uninstaller reads it as UTF-8 too
    part.replace(config.BASE / config.LOCATION)


class Move:
    def __init__(self):
        self.progress: float | None = None
        self.error = ""
        self.hand_over = None  # __main__ ends the program with this, and starts it again

    def run(self, plan: dict) -> None:
        """Nobody may write to the data meanwhile."""
        target = Path(plan["target"])
        if plan["there"]:
            _write(target)
        else:
            self._copy(config.DATA, target)
            _write(target, config.DATA)
        self.hand_over(again)

    def _copy(self, source: Path, target: Path) -> None:
        part = target.with_name(PART)
        shutil.rmtree(part, ignore_errors=True)  # of a move that was cut off
        try:
            part.mkdir()
            files, done = _files(source), 0
            total = sum(f.stat().st_size for f in files) or 1
            for file in files:
                copy = part / file.relative_to(source)
                copy.parent.mkdir(parents=True, exist_ok=True)
                if file == source / DB:
                    with closing(sqlite3.connect(file)) as a, closing(sqlite3.connect(copy)) as b:
                        a.backup(b)
                else:
                    shutil.copy2(file, copy)
                    if copy.stat().st_size != file.stat().st_size:
                        raise OSError(f"{copy} is not complete")
                done += file.stat().st_size
                self.progress = min(done / total, 1)
            store = Store(part / DB)
            for stream in store.list("streams"):  # videos from the computer are kept with their full path
                file = Path(stream.get("file") or "")
                if file.is_relative_to(source):
                    store.update("streams", stream["id"], file=str(target / file.relative_to(source)))
            store.close()
            if target.exists():
                target.rmdir()  # empty: look() has seen that
            part.rename(target)
        except BaseException:
            shutil.rmtree(part, ignore_errors=True)
            raise


def again() -> None:
    """Starts ClipChaser once more. The window that is open finds it by itself."""
    command = [sys.executable, "-m", "clipchaser", *(a for a in sys.argv[1:] if a != "--again"), "--again"]
    if sys.platform == "win32":
        subprocess.Popen(command)
    else:
        os.execv(sys.executable, command)


def _delete(item: Path) -> None:
    """Windows keeps what a program has open: that must not stop the start."""
    if item.is_dir():
        return shutil.rmtree(item, ignore_errors=True)
    with suppress(OSError):
        item.unlink(missing_ok=True)


def empty_old() -> None:
    """After a start from the new folder: the old copy is not needed any more. What is in use waits for the next start."""
    try:
        old = Path((config.BASE / config.LOCATION).read_text("utf-8-sig").splitlines()[1])
    except (OSError, ValueError, IndexError):
        return
    if config.FIXED or old == config.DATA or not (config.DATA / DB).is_file():
        return
    left = []
    if old.is_dir():
        for item in sorted(_items(old), key=lambda p: p.name == DB):  # the database last: it says whose folder this is
            _delete(item)
        for name in (f"{DB}-wal", f"{DB}-shm"):
            _delete(old / name)
        left = _items(old)
        if old != config.BASE and not any(old.iterdir()):
            old.rmdir()
    if left:
        log.warning("could not empty %s yet", old)
    else:
        _write(config.DATA)


def start_moving(move: Move, plan: dict, failed) -> None:
    def run():
        try:
            move.run(plan)
        except Exception as e:
            log.exception("could not move the data")
            move.error = "disk_full" if isinstance(e, OSError) and e.errno == 28 else "place_failed"
            move.progress = None
            failed()

    move.progress, move.error = 0.0, ""
    threading.Thread(target=run, daemon=True, name="clipchaser-move").start()
