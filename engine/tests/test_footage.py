import numpy as np
import pytest

from clipchaser import config, footage


class Sees:
    """In place of the model: each picture is exactly what one of the sentences says."""

    def __init__(self, rows):
        self.rows = rows

    def run(self, _, given):
        assert given["pixel_values"].shape == (len(self.rows), 3, 224, 224)
        return [np.load(config.ASSETS / "footage.npy")[self.rows].copy()]


@pytest.mark.parametrize("rows, foreign, page", [
    ([1, 1, 1, 1, 1], True, False), ([1, 0, 1, 6, 6], True, False), ([1, 6, 6, 5, 9], False, False),
    ([8, 8, 11, 5, 9], False, True), ([8, 5, 5, 9, 9], False, False)])
def test_one_odd_picture_does_not_decide(monkeypatch, rows, foreign, page):
    monkeypatch.setattr(footage, "_pictures", lambda *a: [np.zeros((224, 224, 3), np.uint8)] * len(rows))
    monkeypatch.setattr(footage, "_load", lambda: Sees(rows))
    assert footage.look("x", 0, 1) == {"foreign": foreign, "page": page, "dark": True}


def test_without_the_model_nothing_is_marked(monkeypatch):
    monkeypatch.setattr(footage, "_pictures", lambda *a: [np.full((224, 224, 3), 90, np.uint8)])
    monkeypatch.setattr(footage, "_load", lambda: None)
    assert footage.look("x", 0, 1) == {"foreign": False, "page": False, "dark": False}


def test_a_lit_webcam_does_not_hide_a_dark_game(monkeypatch):
    picture = np.full((224, 224, 3), 10, np.uint8)
    picture[:80, :80] = 250
    monkeypatch.setattr(footage, "_pictures", lambda *a: [picture])
    monkeypatch.setattr(footage, "_load", lambda: None)
    assert footage.look("x", 0, 1, (0, 0, 690, 388))["dark"] and not footage.look("x", 0, 1)["dark"]
