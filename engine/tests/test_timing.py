import numpy as np
import pytest

from clipchaser.media import Context, duration_of, ffmpeg, from_zero
from clipchaser.speech import on_voice, unlooped, unstuck


def sound(*parts):
    """16 kHz: a tone where someone speaks, faint noise in between."""
    audio = np.random.default_rng(0).normal(0, 0.001, 16000 * 4).astype(np.float32)
    for a, b in parts:
        t = np.arange(int(a * 16000), int(b * 16000))
        audio[t] += 0.3 * np.sin(t / 8).astype(np.float32)
    return audio


@pytest.mark.parametrize(("start", "end", "parts", "expected"), [
    (0.7, 1.4, [(1, 1.4)], 1),  # Whisper began in the pause
    (1, 1.4, [(1, 1.4)], 1),
    (0.5, 1.6, [(0.2, 0.7), (1.2, 1.6)], 1.2),  # the word before still sounds, then a pause
    (2, 2.4, [], 2),  # nothing to hold on to
    (1.3, 1.5, [(1.1, 1.5)], 1.1),  # Whisper began late
])
def test_a_word_starts_with_its_sound(start, end, parts, expected):
    word = on_voice([{"text": "a", "start": start, "end": end}], sound(*parts))[0]
    assert word["start"] == pytest.approx(expected, abs=0.02) and word["end"] == end


def test_a_soft_first_letter_belongs_to_the_word():
    audio = sound((1.2, 1.6))
    audio[16000:19200] *= 12  # a hiss from 1.0 s on
    assert on_voice([{"text": "s", "start": 0.8, "end": 1.6}], audio)[0]["start"] == pytest.approx(1, abs=0.02)


def test_a_sentence_without_time_is_dropped():
    said = [{"text": t, "start": s, "end": e} for t, s, e in
            [("bir", 0, 0.3), ("iki", 0.3, 0.3), ("bir", 5, 5), ("iki", 5.3, 5.6), *[("x", 9, 9)] * 3]]
    assert [w["text"] for w in unstuck(said)] == ["bir", "iki", "bir", "iki"]


def test_footage_is_moved_to_begin_at_zero(tmp_path):
    ctx, path = Context(), tmp_path / "src.part.mp4"
    ffmpeg(["-f", "lavfi", "-i", "testsrc=s=64x64:d=2", "-f", "lavfi", "-i", "sine=d=2", "-output_ts_offset", 1.5, path], ctx)
    assert from_zero(path, ctx) == pytest.approx(1.5, abs=0.1)
    assert from_zero(path, ctx) == 0 and duration_of(path) == pytest.approx(2, abs=0.2)
    assert [p.name for p in tmp_path.iterdir()] == ["src.part.mp4"]


def test_a_loop_of_whisper_is_written_once():
    def texts(said):
        return " ".join(w["text"] for w in unlooped([{"text": t} for t in said.split()]))

    assert texts("bak Hüseyin Hüseyin, Hüseyin. hüseyin geldi") == "bak Hüseyin geldi"
    assert texts("evet " + "ne oldu galiba " * 5 + "tamam") == "evet ne oldu galiba tamam"
    assert texts("yok yok yok abi ne oldu ne oldu") == "yok yok yok abi ne oldu ne oldu"
