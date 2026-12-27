"""Speech to words with Whisper, on the graphics card when there is one."""

import json
import logging
import os
import re
import subprocess
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path

from . import config, models
from .media import FFMPEG, NO_WINDOW, Context, MediaError

log = logging.getLogger("clipchaser")
PART = 600  # seconds of a stream heard at a time
AHEAD = 4  # parts downloaded while the graphics card is busy

# Whisper writes subtitle credits over silence and drifts into other scripts on noise
CREDITS = re.compile(r"altyaz[ıi]|izledi[ğg]iniz i[çc]in te[şs]ekk[üu]r|subtitles by|untertitel|sous-titr|amara\.org|�", re.I)
FOREIGN = re.compile(r"[぀-ヿ一-鿿가-힯]")

_model = None
_name = ""  # of the loaded model
_device = ""
_lock = threading.Lock()


def _add_cuda() -> None:
    try:
        import nvidia.cublas
        import nvidia.cudnn
    except ImportError:
        return
    if os.name == "nt":
        for package in (nvidia.cublas, nvidia.cudnn):
            folder = str(Path(next(iter(package.__path__))) / "bin")
            os.add_dll_directory(folder)
            os.environ["PATH"] = f"{folder};{os.environ['PATH']}"


def load():
    """The speech model chosen in the settings. A file that is missing is downloaded first."""
    global _model, _device, _name
    name = config.load_profile().model
    with _lock:
        if _model is None or _name != name:
            _model = None  # the old one makes room before the new one comes
            import numpy as np
            from faster_whisper import WhisperModel

            _add_cuda()
            try:
                model = WhisperModel(name, device="cuda", compute_type="int8_float16", local_files_only=models.here(name))
                # missing CUDA libraries only show up on first use
                list(model.transcribe(np.zeros(16000, dtype=np.float32), language="en")[0])
                _model, _device = model, "cuda"
            except (RuntimeError, ValueError, OSError):
                try:
                    _model, _device = _on_cpu(WhisperModel, name), "cpu"
                except OSError as e:  # the first use downloads it
                    raise MediaError("disk_full" if e.errno == 28 else "no_model", repr(e)) from None
            _name = name
        return _model


def _on_cpu(model_class, name: str):
    # the library uses 4 threads by itself; one per real core was 20% faster on 8 cores
    return model_class(name, device="cpu", compute_type="int8", cpu_threads=max(4, (os.cpu_count() or 8) // 2),
                       local_files_only=models.here(name))


def has_gpu() -> bool:
    import ctranslate2
    return ctranslate2.get_cuda_device_count() > 0


def device() -> str:
    return _device


def _sound(source: list, start: int, length: int) -> bytes:
    run = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-ss", str(start), *source, "-t", str(length), "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, creationflags=NO_WINDOW)
    if run.returncode:
        raise MediaError("video_failed", run.stderr.decode("utf-8", "replace")[-400:])
    if not run.stdout:
        raise MediaError("no_audio")
    return run.stdout


def listen(source: list, length: int, language: str, path: Path, ctx: Context) -> list[dict]:
    """Everything said in a stream, roughly timed: for finding moments, not for captions. `source`: ffmpeg input options.
    Every heard part is saved in `path`, so a stopped scan continues. Without a graphics card this would take hours."""
    if not has_gpu():  # before the model: do not make the scan wait for its download
        return []
    model = load()
    if _device != "cuda":
        return []
    import numpy as np
    from faster_whisper import BatchedInferencePipeline

    heard: dict[int, list[dict]] = {}
    if path.exists():
        for line in path.read_text("utf-8").splitlines():
            try:
                saved, start, words = json.loads(line)
            except ValueError:  # the line being written when the app was killed
                continue
            if saved == language:
                heard[start] = words
    batched = BatchedInferencePipeline(model=model)
    todo = deque(s for s in range(0, length, PART) if s not in heard)
    coming: deque = deque()
    pool = ThreadPoolExecutor(AHEAD)
    try:
        with path.open("a", encoding="utf-8") as f:
            f.write("\n")
            while todo or coming:
                while todo and len(coming) < AHEAD:
                    start = todo.popleft()
                    coming.append((start, pool.submit(_sound, source, start, min(PART, length - start))))
                start, sound = coming.popleft()
                try:
                    audio = np.frombuffer(sound.result(), np.int16).astype(np.float32) / 32768
                except MediaError as e:  # one missing part must not cost the others
                    log.warning("could not hear %s s: %s", start, e)
                    continue
                words = []
                for part in batched.transcribe(audio, language=language, batch_size=4, without_timestamps=False)[0]:
                    ctx.check()
                    said = [] if CREDITS.search(part.text) or FOREIGN.search(part.text) else part.text.split()
                    each = (part.end - part.start) / max(1, len(said))
                    words += [{"text": w, "start": round(start + part.start + i * each, 1),
                               "end": round(start + part.start + (i + 1) * each, 1)} for i, w in enumerate(said)]
                heard[start] = words
                f.write(json.dumps([language, start, words], ensure_ascii=False) + "\n")
                f.flush()
                ctx.progress(len(heard) * PART / max(length, PART), "listen")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return unlooped([w for start in sorted(heard) for w in heard[start]])


def unlooped(words: list[dict]) -> list[dict]:
    """Whisper can get stuck and write one word or a few over and over. Said four times or more, only the first is kept."""
    texts = [w["text"].lower().strip(".,!?…") for w in words]
    out, i = [], 0
    while i < len(words):
        for size in (1, 2, 3, 4):
            times = 1
            while texts[i:i + size] == texts[i + times * size:i + (times + 1) * size]:
                times += 1
            if times >= 4:
                out += words[i:i + size]
                i += times * size
                break
        else:
            out.append(words[i])
            i += 1
    return out


def unstuck(words: list[dict]) -> list[dict]:
    """Whisper sometimes says a sentence twice; the second one gets no time at all."""
    out = []
    for stuck, run in groupby(words, lambda w: w["end"] - w["start"] < 0.02):
        run = list(run)
        if not stuck or len(run) < 3:
            out += run
    return out


def on_voice(words: list[dict], audio) -> list[dict]:
    """Move the start of every word to where its sound begins. Whisper is right inside a sentence, but it starts the
    first word after a pause about 0.3 s early, sometimes 0.8 s, and now and then late. `audio`: 16 kHz mono floats."""
    import numpy as np

    frames = len(audio) // 160  # 10 ms each
    db = 20 * np.log10(np.maximum(np.sqrt((audio[:frames * 160].reshape(frames, 160) ** 2).mean(1)), 1e-5))
    out, before = [], 0.0
    for w in words:
        a, b = int(w["start"] * 100), int(w["end"] * 100) + 1
        here = db[a:b + 15]
        rested = w["start"] - before > 0.05
        if len(here) > 4:
            loud = np.quantile(here, 0.95)
            floor = np.quantile(db[max(0, a - 60):b + 30], 0.1)
            level = (loud + max(floor, loud - 35)) / 2
            voiced = here > level
            begins = [i for i in range(len(here) - 2) if voiced[i:i + 3].all() and not (i and voiced[i - 1])]
            if loud - floor > 6 and begins:
                # inside a sentence 0.12 to 0.2 s is a loud letter later in the word; more than that is a pause
                at = begins[0] if rested or not 12 < begins[0] < 20 else 0
                for i in begins[1:]:  # what comes before a pause is the end of the word before
                    if i >= 25 and not voiced[i - 25:i].any() and i < b - a - 5:
                        at = i
                at += a
                first = max(0, int(before * 100) + 1)
                if rested and at == a:  # already sounding: Whisper was late
                    back = at
                    while back > max(first, a - 40) and db[back - 1] > level:
                        back -= 1
                    at = back if back > max(first, a - 40) else at
                if rested or at > a:  # a soft first letter, like the hiss of an s
                    soft = max(floor + 12, loud - 45)
                    back = at
                    while back > max(first, at - 30) and db[back - 1] > soft:
                        back -= 1
                    at = back if back > max(first, at - 30) else at
                start = min(at / 100, max(w["start"], w["end"] - 0.05))
                w = {**w, "start": round(start if at < a else max(w["start"], start), 3)}
        before = w["end"]
        out.append(w)
    return out


def _masks(model) -> list[int]:
    """The tokens with a star in them. Without them Whisper writes swear words out, so they can be found and bleeped."""
    names = model.hf_tokenizer.get_vocab()
    return [-1, *sorted(i for name, i in names.items() if "*" in name)]


def transcribe(path: Path, language: str, ctx: Context) -> list[dict]:
    import numpy as np

    ctx.progress(0, "model")
    model = load()
    ctx.progress(0.1, "speech")
    # decoded here because faster-whisper's own reader breaks on newer av releases
    pcm = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-af",
                          "aresample=async=1:first_pts=0", "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, creationflags=NO_WINDOW)
    if pcm.returncode:
        raise MediaError("video_failed", pcm.stderr.decode("utf-8", "replace")[-400:])
    audio = np.frombuffer(pcm.stdout, dtype=np.float32)
    if not len(audio):
        return []
    words = _written(model, audio, language, ctx)
    stuck = len(words) - len(unlooped(words))
    if stuck >= 6:  # or really said that often: then the second try has it too. "yok yok yok yok" is no loop
        again = _written(model, audio, language, ctx, condition_on_previous_text=False)
        if again and len(again) - len(unlooped(again)) < stuck / 2:
            words = again
    return on_voice(unstuck(words), audio)


def _written(model, audio, language: str, ctx: Context, **options) -> list[dict]:
    # no initial_prompt (its words leak into the text), and condition_on_previous_text stays on for the first try
    segments, info = model.transcribe(audio, language=language, word_timestamps=True, vad_filter=True,
                                      suppress_tokens=_masks(model), **options)
    words: list[dict] = []
    for segment in segments:
        ctx.progress(0.1 + 0.9 * segment.end / max(1, info.duration), "speech")
        if CREDITS.search(segment.text) or FOREIGN.search(segment.text):
            continue
        for w in segment.words or []:
            text = w.word.strip()
            if not text:
                continue
            if words and text[0] in "'’-":  # Whisper splits suffixes ("Ali" + "'nin")
                words[-1]["text"] += text
                words[-1]["end"] = round(w.end, 3)
            else:
                words.append({"text": text, "start": round(w.start, 3), "end": round(w.end, 3)})
    return words
