import pytest

from clipchaser.config import Fix
from clipchaser.spelling import correct


def said(text):
    return [{"text": t, "start": float(i), "end": i + 0.5} for i, t in enumerate(text.split())]


def fixed(text, *fixes, language="tr"):
    return " ".join(w["text"] for w in correct(said(text), [Fix(**f) for f in fixes], language))


@pytest.mark.parametrize(("heard", "right"), [
    ("Patrik geldi.", "Patrick geldi."),
    ("Patrik'in arabası", "Patrick'in arabası"),
    ("patrick, dur!", "Patrick, dur!"),
    ("Hatrick geldi", "Hatrick geldi"),  # another first letter
    ("patrik kilisede", "patrik kilisede"),  # an ordinary word: no capital
    ("Patron geldi", "Patron geldi"),
])
def test_a_name_is_recognised_with_a_small_mistake(heard, right):
    assert fixed(heard, {"write": "Patrick"}) == right


def test_a_short_name_is_only_recognised_exactly():
    assert fixed("Ali Alo ali", {"write": "Ali"}) == "Ali Alo Ali"


def test_turkish_letters_are_compared_as_turkish():
    assert fixed("ISTAKOZ ıstakoz istakoz", {"write": "Istakoz"}) == "Istakoz Istakoz istakoz"


def test_a_known_mistake_is_replaced_whatever_it_looks_like():
    fixes = {"heard": "konuma tegeliyorum", "write": "konum at geliyorum"}, {"heard": "otoborga", "write": "otoparka"}
    out = correct(said("Bana konuma tegeliyorum. Otoborga gidelim"), [Fix(**f) for f in fixes], "tr")
    assert " ".join(w["text"] for w in out) == "Bana konum at geliyorum. otoparka gidelim"
    assert out[1]["start"] == 1 and out[3]["end"] == 2.5  # three words in the time of two
    assert all(a["end"] <= b["start"] for a, b in zip(out, out[1:], strict=False))


def test_nothing_changes_without_a_dictionary_and_own_decisions_stay():
    words = [{"text": "Patrik", "start": 0, "end": 1, "censor": True}]
    assert correct(words, [], "tr") == words
    assert correct(words, [Fix(write="Patrick")], "tr")[0]["censor"] is True
