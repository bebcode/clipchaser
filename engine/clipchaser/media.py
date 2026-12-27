"""ffmpeg runner with progress and cancellation. The program itself comes with the imageio-ffmpeg package."""

import subprocess
import threading
import uuid
from collections import deque
from collections.abc import Callable
from functools import cache
from pathlib import Path

import imageio_ffmpeg

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Kick segments have no file extension, which ffmpeg refuses by default. The protocol list keeps a hostile
# playlist from reading local files.
# Without a timeout (in microseconds) a lost connection keeps ffmpeg waiting for good.
REMOTE = ["-protocol_whitelist", "https,tls,tcp,crypto", "-rw_timeout", "15000000"]
HLS_OPTIONS = {"-allowed_extensions": "ALL", "-allowed_segment_extensions": "ALL", "-extension_picky": "0"}
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


@cache
def hls_input() -> list[str]:
    """Input options for a remote playlist. Older ffmpeg builds do not know, or need, all of them."""
    known = subprocess.run([FFMPEG, "-hide_banner", "-h", "demuxer=hls"], capture_output=True, text=True,
                           creationflags=NO_WINDOW).stdout
    return [*REMOTE, *(part for option in HLS_OPTIONS.items() if f"{option[0]} " in known for part in option)]


class Cancelled(Exception):
    pass


class MediaError(Exception):
    """A code that the panel explains (web/src/lib/errors.ts). The detail, for example what ffmpeg said, is for the log."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.detail = detail


class Context:
    """What a running task may use: report progress, notice cancellation."""

    def __init__(self, report: Callable[[float, str], None] | None = None):
        self.stop = threading.Event()
        self.done = 0.0
        self._report = report

    def progress(self, value: float, message: str = "") -> None:
        self.check()
        self.done = value
        if self._report:
            self._report(min(max(value, 0.0), 1.0), message)

    def check(self) -> None:
        if self.stop.is_set():
            raise Cancelled


def ffmpeg(args: list, ctx: Context, duration: float = 0, message: str = "", cwd: Path | None = None,
           span: tuple[float, float] = (0, 1)) -> None:
    cmd = [FFMPEG, "-y", "-nostdin", "-loglevel", "error", "-progress", "pipe:1", *map(str, args)]
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    errors: deque[str] = deque(maxlen=20)
    reader = threading.Thread(target=lambda: errors.extend(proc.stderr), daemon=True)
    reader.start()
    # a stalled download prints nothing, so cancellation cannot rely on the progress loop alone
    done = threading.Event()

    def watch():
        while not done.wait(0.3):
            if ctx.stop.is_set():
                proc.kill()
                return

    threading.Thread(target=watch, daemon=True).start()
    try:
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and duration and value.lstrip("-").isdigit():
                part = min(max(int(value) / 1e6 / duration, 0), 1)
                ctx.progress(span[0] + (span[1] - span[0]) * part, message)
        proc.wait()
    finally:
        done.set()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    reader.join(2)
    ctx.check()
    if proc.returncode:
        said = "".join(errors).strip()[-600:] or f"ffmpeg exit {proc.returncode}"
        raise MediaError("disk_full" if "No space left on device" in said else "video_failed", said)


def part_of(path: Path) -> Path:
    """Where a video is written until it is whole. Never the same name twice: after a crash the old ffmpeg may still be
    writing while the task runs again. The worker deletes what is left of them when it starts."""
    return path.with_suffix(f".{uuid.uuid4().hex[:8]}.part{path.suffix}")


def duration_of(path: Path) -> float:
    import av

    try:
        with av.open(str(path)) as media:
            return media.duration / av.time_base
    except (av.FFmpegError, TypeError):  # TypeError: a file without a known duration
        raise MediaError("unreadable") from None


def from_zero(path: Path, ctx: Context) -> float:
    """Make a file that begins later than second 0 begin there, and return by how much it did. A download that starts
    between two key frames leaves such a gap: browsers wait through it and ffmpeg skips it, so captions would drift."""
    import av

    with av.open(str(path)) as media:
        late = max(0, media.start_time or 0) / av.time_base
    if late < 0.1:  # up to two frames remain, from how the video is ordered
        return 0
    moved = part_of(path)
    ffmpeg(["-i", path, "-map", "0", "-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", moved], ctx)
    moved.replace(path)
    return late


def codecs(path: Path) -> list[tuple[str, str | None]]:
    """(codec, pixel format) of every video and audio stream."""
    import av

    with av.open(str(path)) as media:
        streams = (*media.streams.video, *media.streams.audio)
        return [(s.codec_context.name, getattr(s.codec_context, "pix_fmt", None)) for s in streams]


def has_audio(path: Path) -> bool:
    import av

    with av.open(str(path)) as media:
        return bool(media.streams.audio)
