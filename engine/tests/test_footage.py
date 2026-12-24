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


@pytest.mark.parametrize("rows, foreign", [([1, 1, 1, 1, 1], True), ([1, 0, 1, 6, 6], True), ([1, 6, 6, 5, 9], False)])
def test_one_odd_picture_does_not_decide(monkeypatch, rows, foreign):
    monkeypatch.setattr(footage, "_pictures", lambda *a: [np.zeros((224, 224, 3), np.uint8)] * len(rows))
    monkeypatch.setattr(footage, "_load", lambda: Sees(rows))
    assert footage.not_theirs("x", 0, 1) is foreign


def test_without_the_model_nothing_is_marked(monkeypatch):
    monkeypatch.setattr(footage, "_pictures", lambda *a: [np.zeros((224, 224, 3), np.uint8)])
    monkeypatch.setattr(footage, "_load", lambda: None)
    assert footage.not_theirs("x", 0, 1) is False
