"""Where somebody laughs in the sound of a stream. For streams with few people in chat, who say too little about a moment.

A small model that names sounds (AudioSet, 26 MB) hears four seconds at a time. It runs on the processor: an hour takes
about 40 s on four cores. Measured 2026-12-29, see docs/design.md."""

import functools
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from .media import Context, MediaError
from .moments import GAP, SKIP_START
from .speech import _sound

log = logging.getLogger("clipchaser")
REPO, REVISION = "k2-fsa/sherpa-onnx-zipformer-small-audio-tagging-2024-04-15", "c24f9d0fdf7d0b8c0c4f9733aa0cac51fda10c95"
FILE = "model.int8.onnx"
LAUGHTER = slice(16, 22)  # its names for laughing: laughter, baby laughter, giggle, snicker, belly laugh, chuckle
SURE = 0.4
HEARD, STEP = 4, 2  # seconds heard at a time, and between two of them
PART = 600
RATE, FRAME, HOP, FFT, BANDS = 16000, 400, 160, 512, 80
BEFORE, AFTER = 30, 15  # seconds kept around a laugh: the joke comes first


def _load():
    import onnxruntime
    from huggingface_hub import hf_hub_download

    try:
        path = hf_hub_download(REPO, FILE, revision=REVISION, local_files_only=True)
    except OSError:
        path = hf_hub_download(REPO, FILE, revision=REVISION)
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1  # the parts of the stream share the processor instead
    return onnxruntime.InferenceSession(path, options, providers=["CPUExecutionProvider"])


@functools.cache
def _bands():
    """How much each frequency counts for each of the 80 bands, as Kaldi has it."""
    import numpy as np

    def mel(hz):
        return 1127 * np.log(1 + np.asarray(hz) / 700)

    edges = np.linspace(mel(20), mel(RATE / 2 - 400), BANDS + 2)
    at = mel(np.arange(FFT // 2) * RATE / FFT)[:, None]
    up, down = (at - edges[:-2]) / (edges[1:-1] - edges[:-2]), (edges[2:] - at) / (edges[2:] - edges[1:-1])
    return np.maximum(0, np.minimum(up, down)).astype(np.float32)


def features(audio):
    """What the model was trained on: Kaldi's log-mel bands, 100 times a second. `audio`: 16 kHz mono floats."""
    import numpy as np

    count = (len(audio) + HOP // 2) // HOP
    left = (FRAME - HOP) // 2
    padded = np.pad(audio, (left, FRAME), mode="symmetric")
    frames = np.lib.stride_tricks.sliding_window_view(padded, FRAME)[::HOP][:count].astype(np.float32)
    frames = frames - frames.mean(1, keepdims=True)
    frames = frames - 0.97 * np.concatenate([frames[:, :1], frames[:, :-1]], 1)
    window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(FRAME) / (FRAME - 1))) ** 0.85
    power = np.abs(np.fft.rfft(frames * window, FFT)[:, :-1]) ** 2
    return np.log(np.maximum(power @ _bands(), np.finfo(np.float32).eps)).astype(np.float32)


def _laughs(model, audio, start: int) -> list[tuple[int, float]]:
    import numpy as np

    out = []
    for at in range(0, len(audio) // RATE - HEARD + 1, STEP):
        seen = features(audio[at * RATE:(at + HEARD) * RATE])
        said = model.run(None, {"x": seen[None], "x_lens": np.array([len(seen)], np.int64)})[0][0]
        out.append((start + at, float(said[LAUGHTER].max())))
    return out


def laughing(source: list, length: int, ctx: Context) -> list[tuple[int, float]] | None:
    """(second, how sure) of every laugh. `source`: ffmpeg input options. None when the sound or the model is not there."""
    import numpy as np

    def hear(start: int) -> list[tuple[int, float]]:
        ctx.check()
        audio = np.frombuffer(_sound(source, start, min(PART, length - start)), np.int16).astype(np.float32) / 32768
        ctx.check()
        return _laughs(model, audio, start)

    ctx.progress(0, "audio")
    found, missing = [], 0
    pool = ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2)))
    try:
        model = _load()
        starts = range(0, length, PART)
        jobs = [pool.submit(hear, start) for start in starts]
        for done, job in enumerate(as_completed(jobs), 1):
            try:
                found += job.result()
            except MediaError as e:  # one missing part must not cost the others
                missing += 1
                log.warning("could not hear a part of the stream: %s", e)
            ctx.progress(done / len(starts), "audio")
    except (OSError, RuntimeError, ValueError) as e:  # offline: the scan goes on without
        log.warning("cannot look for laughter: %s", e)
        return None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return None if missing == len(starts) else sorted(m for m in found if m[1] >= SURE)


def moments(laughs: list[tuple[int, float]], n: int, length: int,
            taken: list[tuple[int, int]] = ()) -> list[tuple[int, int]]:
    """(start, end) around the surest laughs, sorted by time."""
    picked: list[tuple[int, int, int]] = []
    for at, _ in sorted(laughs, key=lambda m: -m[1]):
        start, end = max(0, at - BEFORE), min(length, at + AFTER)
        if (len(picked) < n and at >= min(SKIP_START, length // 10) and all(abs(at - p) >= GAP for p, _, _ in picked)
                and not any(start < b and a < end for a, b in taken)):
            picked.append((at, start, end))
    return [(a, b) for _, a, b in sorted(picked)]
