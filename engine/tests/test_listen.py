import json
from types import SimpleNamespace

import ctranslate2
import faster_whisper

from clipchaser import speech
from clipchaser.media import Context, MediaError


def test_listening_continues_and_survives_a_missing_part(tmp_path, monkeypatch):
    asked = []

    def sound(source, start, length):
        asked.append((start, length))
        if start == 1200:
            raise MediaError("gone")
        return b"\0\0" * 16000

    class Model:
        def __init__(self, model):
            pass

        def transcribe(self, audio, **options):
            return [SimpleNamespace(text=" lan ne", start=1.0, end=2.0)], None

    monkeypatch.setattr(speech, "_sound", sound)
    monkeypatch.setattr(speech, "load", lambda: None)
    monkeypatch.setattr(speech, "_device", "cuda")
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    monkeypatch.setattr(faster_whisper, "BatchedInferencePipeline", Model)
    path = tmp_path / "speech.jsonl"
    path.write_text(json.dumps(["tr", 0, [{"text": "eski", "start": 5, "end": 6}]]) + '\n["tr", 600, [{"te', "utf-8")

    words = speech.listen([], 1500, "tr", path, Context())
    assert sorted(asked) == [(600, 600), (1200, 300)]
    assert [(w["text"], w["start"]) for w in words] == [("eski", 5), ("lan", 601.0), ("ne", 601.5)]

    asked.clear()
    assert speech.listen([], 1500, "tr", path, Context()) == words and asked == [(1200, 300)]
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 0)
    monkeypatch.setattr(speech, "load", lambda: 1 / 0)  # no card: the model is not even loaded
    assert speech.listen([], 1500, "tr", path, Context()) == []
