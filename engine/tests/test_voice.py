import threading

import numpy as np
import pytest

from clipchaser import moments, voice
from clipchaser.media import Cancelled, Context, MediaError


class Hears:
    """In place of the model: a loud sound is laughter."""

    def run(self, _, given):
        assert given["x"].shape == (1, 400, 80) and given["x_lens"].tolist() == [400]
        out = np.zeros((1, 527), np.float32)
        out[0, 18] = given["x"].mean() > 0
        return [out]


def noise(length, laugh=None):
    out = np.random.default_rng(1).normal(0, 1e-4, length * 16000)
    if laugh is not None:
        out[laugh * 16000:(laugh + 4) * 16000] *= 3000
    return (np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes()


def test_a_laugh_is_found_and_a_missing_part_costs_only_itself(monkeypatch):
    def sound(source, start, length):
        if start == 600:
            raise MediaError("gone")
        return noise(length, 40 if start == 1200 else None)

    monkeypatch.setattr(voice, "_load", Hears)
    monkeypatch.setattr(voice, "_sound", sound)
    assert 1240 in [at for at, _ in voice.laughing([], 1300, Context())]
    assert all(1236 < at < 1244 for at, _ in voice.laughing([], 1300, Context()))


def test_without_the_sound_or_the_model_the_scan_goes_on(monkeypatch):
    def gone(*a):
        raise MediaError("gone")

    monkeypatch.setattr(voice, "_load", Hears)
    monkeypatch.setattr(voice, "_sound", gone)
    assert voice.laughing([], 1300, Context()) is None
    monkeypatch.setattr(voice, "_load", lambda: (_ for _ in ()).throw(OSError("offline")))
    assert voice.laughing([], 1300, Context()) is None


def test_a_cancelled_scan_stops(monkeypatch):
    ctx, started = Context(), threading.Event()

    def sound(*a):
        started.set()
        ctx.stop.set()
        return noise(10)

    monkeypatch.setattr(voice, "_load", Hears)
    monkeypatch.setattr(voice, "_sound", sound)
    with pytest.raises(Cancelled):
        voice.laughing([], 6000, ctx)
    assert started.is_set()


def test_the_surest_laughs_become_moments_that_do_not_overlap():
    laughs = [(10, 0.9), (2000, 0.6), (2040, 0.5), (4000, 0.45), (5000, 0.8)]
    assert voice.moments(laughs, 5, 7200) == [(1970, 2015), (3970, 4015), (4970, 5015)]
    assert voice.moments(laughs, 1, 7200) == [(4970, 5015)]
    assert voice.moments(laughs, 5, 7200, [(4990, 5050)]) == [(1970, 2015), (3970, 4015)]
    assert voice.moments(laughs, 0, 7200) == []


def test_a_chat_is_thin_when_few_people_write_in_its_busiest_moments():
    def chat(people):
        said = [(at + i / 5, f"p{i}", "KEKW") for at in (2030, 4030, 6030) for i in range(people)]
        counts = [0.0] * 7200
        for t, _, _ in said:
            counts[int(t)] += 1
        return moments.thin(counts, said, 3)

    assert chat(4) and chat(0) and not chat(12)
