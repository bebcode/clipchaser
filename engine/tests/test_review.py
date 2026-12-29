import json

import pytest

from clipchaser import review
from clipchaser.captions import matcher
from clipchaser.config import Fix, Profile
from clipchaser.worker import new_edit


def said(text, start=0.0, each=0.4):
    return [{"text": w, "start": start + i * each, "end": start + (i + 1) * each - 0.02} for i, w in enumerate(text.split())]


def clip(words, second, **fields):
    return {"edit": {**new_edit(0, 30), "words": words}, "second": second, "score": 3.0, "laughter": 0.6, **fields}


def kinds(*a, profile=None, chat=True, **fields):
    return [p["kind"] for p in review.problems(clip(*a, **fields), profile or Profile(), chat)]


TALK = "bak şimdi bu araba kimin acaba yoldan geçerken gördük onu dün gece"


def test_two_hearings_that_agree_are_fine():
    assert kinds(said(TALK), said(TALK, 1.5)) == []


def test_a_swear_word_heard_as_something_else_is_bleeped():
    ours, theirs = said("Tezcan senin götürüş sekeyim. Yavaş!"), said("Tezcan senin götünü sekeyim. Yavaş!", 1.5)
    assert kinds(ours, theirs) == ["swear"]
    fixed = review.bleep_missed(ours, theirs, Profile())
    assert [w["text"] for w in fixed if w.get("censor")] == ["götürüş"]
    assert kinds(fixed, theirs) == []


def test_a_swear_word_that_is_nowhere_in_the_captions_is_reported():
    ours, theirs = said("üç kilometre bak bak"), said("üç kilometre siktir git bak bak")
    assert review.bleep_missed(ours, theirs, Profile()) == ours
    assert review.problems(clip(ours, theirs), Profile(), True)[0] == {"kind": "swear", "at": [1.0]}
    assert "swear" not in kinds(ours, theirs, profile=Profile(censor=False))


def test_one_word_here_and_two_there_is_the_same_swear():
    assert kinds(said("fazla koymuşuz amına koyayım ya"), said("fazla koymuşuz amınakoyim ya", 3)) == []


def test_a_name_that_sounds_like_a_swear_word_is_a_name():
    ours, theirs = said("Efendim bendeniz Patrick Pich."), said("Efendim bendeniz Petrik Piç.")
    assert review.bleep_missed(ours, theirs, Profile()) == ours and "swear" not in kinds(ours, theirs)
    hit = matcher(Profile(dictionary=[Fix(write="Piç")]))
    assert not hit("Piç") and not hit("Piç'in") and hit("piç") and hit("orospu")


def test_what_the_streamer_decided_stays():
    ours = said("Tezcan senin götürüş sekeyim.")
    ours[2]["censor"] = False
    theirs = said("Tezcan senin götünü sekeyim.")
    assert review.bleep_missed(ours, theirs, Profile()) == ours


def test_speech_without_captions_is_a_gap_and_a_rough_time_is_not():
    talk = said(TALK)
    lost = [*talk, *said("sonra polisler geldi kaçtık hemen", 10)]
    [gap] = [p for p in review.problems(clip(talk, lost), Profile(), True) if p["kind"] == "gap"]
    assert gap["at"] == [round(talk[-1]["end"], 2)]
    ours = [*talk, *said("burası biraz karanlık", 9)]
    assert "gap" not in kinds(ours, [*talk, *said("burası biraz karanlık", 7)])


def test_captions_nobody_can_trust():
    assert kinds(said(TALK), said("tamamen başka şeyler söylüyor herif valla ne dedi ki")) == ["unsure"]
    assert kinds(said(TALK + " yapа"), said(TALK)) == ["unsure"]  # its last letter is Cyrillic


def test_only_the_chat_of_a_found_moment_is_judged():
    same = said(TALK)
    assert kinds(same, same, laughter=0.1) == ["quiet"]
    assert kinds(same, same, laughter=0.1, chat=False) == [] == kinds(same, same, laughter=0, score=None)


def test_what_was_cut_out_does_not_count():
    ours, theirs = said(TALK), [*said(TALK), *said("siktir git lan buradan hemen", 12)]
    whole = clip(ours, theirs)
    assert {p["kind"] for p in review.problems(whole, Profile(), True)} == {"swear", "gap"}
    whole["edit"]["end"] = 8
    assert review.problems(whole, Profile(), True) == []


@pytest.mark.parametrize("last, whole", [(700, False), (590, True), (601, True)])
def test_a_part_that_was_not_heard(tmp_path, last, whole):
    path = tmp_path / "speech.jsonl"
    path.write_text(json.dumps(["tr", 0, said("lan", 580)]) + '\n["tr", 600, [{"te', "utf-8")
    heard = review.second_hearing(path, "tr", 570, last)
    assert (heard == [{"text": "lan", "start": 10, "end": 10.38}]) if whole else heard is None
    assert review.second_hearing(path, "en", 570, last) is None
    assert review.second_hearing(tmp_path / "none", "tr", 0, 10) is None


def test_a_clip_heard_once_only_waits_when_clips_are_prepared_without_asking():
    assert kinds(said(TALK), None) == [] and kinds(said(TALK), None, profile=Profile(auto=True)) == ["once"]


def test_one_laugh_is_enough_where_few_people_write():
    def quiet(**fields):
        return "quiet" in kinds(said(TALK), said(TALK, 1.5), **fields)

    assert not quiet(laughter=0.12, writers=3)
    assert quiet(laughter=0, writers=3) and quiet(laughter=0, writers=0)
    assert quiet(laughter=0.12, writers=20)
    assert quiet(laughter=0.12)  # found by an older version, which did not count them
