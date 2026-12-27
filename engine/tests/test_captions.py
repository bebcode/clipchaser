import re
from typing import get_args

import pytest

from clipchaser.captions import build_ass, captions, censor, fit, group_words, kept_parts, output_time, stamp, upper
from clipchaser.config import CaptionStyle, Profile
from clipchaser.worker import new_edit


def words(text, step=0.3):
    return [{"text": t, "start": i * step, "end": i * step + 0.25} for i, t in enumerate(text.split())]


def edit(text, end=10, **fields):
    return {**new_edit(0, end), "words": words(text), **fields}


def test_groups_are_short_and_break_at_punctuation():
    assert [len(g) for g in group_words(words("bir iki üç. dört beş altı yedi"))] == [3, 3, 1]


def test_turkish_capitals():
    assert upper("istanbul ılık", "tr") == "İSTANBUL ILIK"
    assert upper("istanbul", "en") == "ISTANBUL"


def test_censor_masks_swears_but_not_lookalikes():
    out, beeps = censor(words("orospu Döl, götür SIKINTI? AMMINA salak"), Profile(language="tr"))
    assert [w["text"] for w in out] == ["o*****", "D**,", "götür", "SIKINTI?", "A*****", "salak"]
    assert len(beeps) == 3


def test_a_slurred_swear_is_bleeped_only_before_its_second_half():
    assert [w["text"] for w in censor(words("Uğur uspı çocuklarını gördü"), Profile())[1]] == ["uspı"]
    assert not censor(words("uspı dedi çocuklar"), Profile())[1]
    assert not censor(words("uspı çocuklarını"), Profile(language="en"))[1]
    assert [w["text"] for w in censor(words("senin namına koyayım."), Profile())[1]] == ["namına"]
    assert not censor(words("onun namına konuştum"), Profile())[1]
    assert [w["text"] for w in censor(words("abona koyayım Ros bu çocuğu"), Profile())[1]] == ["abona", "Ros"]
    assert [w["text"] for w in censor(words("amana koyayım Oroslu çocuğu"), Profile())[1]] == ["amana", "Oroslu"]
    assert not censor(words("adamı amana davet etti, amir geldi"), Profile())[1]
    assert not censor(words("namına koyayım"), Profile(censor_allowed=["amına*"]))[1]


def test_own_words_and_switching_censor_off():
    assert censor(words("Salak!"), Profile(censor_words=["salak"]))[0][0]["text"] == "S****!"
    assert censor(words("orospu"), Profile(censor=False)) == (words("orospu"), [])


def test_caption_times_do_not_overlap():
    groups = captions(edit("bir iki üç dört beş altı yedi sekiz"), Profile())
    assert all(a["end"] <= b["start"] for a, b in zip(groups, groups[1:], strict=False))


def test_long_word_shrinks():
    assert fit("KISA", 90, 14) == 90 and fit("ÇEKOSLOVAKYALILAŞTIRAMADIKLARIMIZ", 90, 14) < 45


def test_stamp_rounds_into_the_next_minute():
    assert stamp(59.999) == "0:01:00.00" and stamp(-1) == "0:00:00.00"


@pytest.mark.parametrize("layout", ["cam", "blur", "fill"])
def test_ass_has_every_word_and_no_injected_tags(layout):
    ass = build_ass(edit(r"bir {\b1}iki üç", hook="MASAYI KİM\nÇALDI?"), Profile(name="Kanal"), layout)
    assert ass.count("Dialogue: 0,") == 3 and r"MASAYI KİM\NÇALDI?" in ass and r"{\b1}" not in ass


@pytest.mark.parametrize(
    ("text", "masked"),
    [("amkkkk", True), ("sikke", False), ("siktir", True), ("piçin", False), ("amkara", False)],
)
def test_the_built_in_list(text, masked):
    assert bool(censor(words(text), Profile())[1]) == masked


def test_the_lists_can_be_changed():
    assert not censor(words("orospu"), Profile(censor_allowed=["orospu*"]))[1]
    assert len(censor(words("salaklar salak"), Profile(censor_words=["salak*"]))[1]) == 2
    assert not censor(words("bir"), Profile(censor_words=["*", " "]))[1]


def test_a_clip_and_a_word_decide_for_themselves():
    said = words("orospu merhaba")
    assert not censor(said, Profile(), on=False)[1] and len(censor(said, Profile(censor=False), on=True)[1]) == 1
    said[0]["censor"], said[1]["censor"] = False, True
    assert [w["text"] for w in censor(said, Profile())[0]] == ["orospu", "m******"]


def test_parts_cut_out_of_the_middle():
    e = {"start": 2, "end": 20, "cuts": [[10, 12], [5, 6], [11, 14], [0, 3], [19, 40]]}
    parts = kept_parts(e)
    assert parts == [(3, 5), (6, 10), (14, 19)]
    assert [output_time(t, parts) for t in (0, 4, 5.5, 7, 13, 15, 30)] == [0, 1, 2, 3, 6, 7, 11]


def test_words_in_a_cut_disappear_and_the_rest_moves_up():
    e = edit("bir iki üç dört", cuts=[[0.29, 0.56]])
    shown = [w["text"] for c in captions(e, Profile()) for w in c["words"]]
    assert shown == ["BİR", "ÜÇ", "DÖRT"]
    assert "0:00:00.33" in build_ass(e, Profile(), "blur")  # "üç" was at 0.60


@pytest.mark.parametrize("look", get_args(CaptionStyle.model_fields["look"].annotation))
def test_styles(look):
    style = CaptionStyle(look=look, font="bold", size=0.6, words=5, y=900, colour="#00FF80", capitals=False).model_dump()
    ass = build_ass(edit("bir iki üç dört beş altı", style=style), Profile(outro=False), "blur")
    lines = [line for line in ass.splitlines() if line.startswith("Dialogue")]
    assert len(lines) == {"pop": 6, "box": 6, "neon": 4}.get(look, 2)
    place = r"\move(540,946,540,900,0,180)\fs79" if look in ("soft", "panel") else r"\pos(540,900)\fs79"
    assert all(place in line for line in lines)
    assert look == "plain" or r"\t(" in ass or r"\kf" in ass
    said = re.sub(r"\{[^}]*\}", "", ass)  # "type" has tags between the letters
    assert "bir" in said and "BİR" not in said


def test_words_light_up_when_they_are_said():
    e = edit("bir iki", style=CaptionStyle(look="soft").model_dump(), cuts=[[0.15, 0.25]])
    line = next(x for x in build_ass(e, Profile(outro=False), "blur").splitlines() if "İKİ" in x)
    assert line.index(r"\t(0,80,") < line.index("BİR") < line.index(r"\t(200,280,") < line.index("İKİ")  # 0.1 s is cut out


def test_the_opening_can_be_styled_and_switched_off():
    e = edit("bir", hook="KİM\nÇALDI")
    plain = Profile(outro=False)
    assert "Hook,," in build_ass(e, plain, "blur").split("[Events]")[1]
    assert "KİM" not in build_ass({**e, "hook_on": False}, plain, "blur")
    styled = build_ass({**e, "hook_style": {"look": "outline", "colour": "#112233", "seconds": 3, "y": 900}}, plain, "blur")
    line = next(x for x in styled.splitlines() if "KİM" in x)
    assert ",0:00:03.00,Cap," in line and "332211" in line and ",900)" in line


def test_a_swear_word_whisper_masked_itself_is_bleeped_too():
    assert [w["text"] for w in censor(words("s**tik dedi 5* otel"), Profile())[1]] == ["s**tik"]
