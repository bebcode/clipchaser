"""Does a clip show television, a film or someone else's video? A guess, so it only puts a mark on the clip.

CLIP compares a picture with sentences. assets/footage.npy holds the sentences as CLIP sees them, so only the half of
the model that looks at pictures is needed (89 MB). It runs on the processor, 22 ms a picture."""

import logging
import threading
from pathlib import Path

from .config import ASSETS

log = logging.getLogger("clipchaser")
REPO, REVISION = "Xenova/clip-vit-base-patch32", "6b7c523703ae26e39be4b03774966f8571c7f523"
FILE = "onnx/vision_model_quantized.onnx"
THEIRS = 5  # the first rows: a talk show, the news, a film or series, football, a music video. The rest: games, desktop, webcam
SURE = 0.7  # measured 2026-12-24, see docs/design.md
PICTURES = 5
MEAN, SPREAD = (0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711)

_lock = threading.Lock()
_model = None
_failed = False  # offline: not every clip should wait for it again


def _load():
    global _model, _failed
    with _lock:
        if _model is None and not _failed:
            try:
                import onnxruntime
                from huggingface_hub import hf_hub_download

                try:
                    path = hf_hub_download(REPO, FILE, revision=REVISION, local_files_only=True)
                except OSError:
                    path = hf_hub_download(REPO, FILE, revision=REVISION)
                _model = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])
            except Exception as e:  # clips are fine without the mark
                _failed = True
                log.warning("cannot look for television in clips: %s", e)
        return _model


def _pictures(path: Path, start: float, end: float) -> list:
    import cv2

    cap, out = cv2.VideoCapture(str(path)), []
    try:
        for k in range(PICTURES):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (start + (end - start) * (k + 0.5) / PICTURES))
            ok, frame = cap.read()
            if ok:
                small = cv2.resize(frame, (224, 224), interpolation=cv2.INTER_AREA)
                out.append(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
    return out


def not_theirs(path: Path, start: float, end: float) -> bool:
    """True when most of the clip looks like somebody else's footage."""
    import numpy as np

    pictures, model = _pictures(path, start, end), _load()
    if not pictures or not model:
        return False
    seen = ((np.stack(pictures) / 255 - MEAN) / SPREAD).transpose(0, 3, 1, 2).astype(np.float32)
    seen = model.run(None, {"pixel_values": seen})[0]
    seen /= np.linalg.norm(seen, axis=1, keepdims=True)
    fits = 100 * seen @ np.load(ASSETS / "footage.npy").T
    fits = np.exp(fits - fits.max(1, keepdims=True))
    return bool(np.median(fits[:, :THEIRS].sum(1) / fits.sum(1)) >= SURE)
