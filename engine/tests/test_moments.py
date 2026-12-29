import random

import pytest

from clipchaser import moments
from clipchaser.media import Context
from clipchaser.moments import (
    MAX_LEN,
    MIN_LEN,
    ChatLog,
    buckets,
    clip_count,
    find_moments,
    find_talk,
    funniest,
    is_greeting,
    laughs,
    laughter,
    reactions,
    scan_chat,
    settle,
    top_words,
)
from clipchaser.sources import Vod


def test_sharp_spike_and_sustained_hype_are_both_found():
    counts = [3.0] * 7200
    counts[2000:2010] = [15.0] * 10
    counts[4000:4060] = [5.0] * 60
    spike, hype = find_moments(counts, 2)
    assert spike[0] < 2000 < spike[1] and hype[0] <= 4000 < hype[1]
    assert all(MIN_LEN <= b - a <= MAX_LEN for a, b, _ in (spike, hype))


def test_a_short_video_has_room_for_two():
    counts = [0.5] * 160
    counts[30:38] = counts[100:108] = [6.0] * 8
    found = find_moments(counts, 6)
    assert all(any(a < at < b for a, b, _ in found) for at in (30, 100))


def test_a_small_channel_still_gets_its_moments():
    counts = [0.0] * 7200
    counts[2000:2003] = [1.0] * 3  # three people in ten seconds
    counts[5000:5002] = [1.0] * 2  # two is a conversation
    assert [a < 2000 < b for a, b, _ in find_moments(counts, 5)] == [True]


def test_quiet_and_empty_chat_has_no_moments():
    assert find_moments([0.0] * 3600, 5) == []
    assert find_moments([], 5) == []


@pytest.mark.parametrize("text", ["sa", "Saaa abi", "AÇ AÇ AÇ", "selam kanka", "[emote:4507111:kanalSA]", "hoş geldin"])
def test_greetings(text):
    assert is_greeting(text)


@pytest.mark.parametrize("text", ["KEKW", "[emote:37226:KEKW]", "çok iyi", "ahahah"])
def test_reactions_are_not_greetings(text):
    assert not is_greeting(text)


def test_top_words_uses_emote_names():
    chat = [(1.0, str(i), "[emote:1:KEKW] oha") for i in range(3)]
    assert set(top_words(chat, 0, 10)) == {"KEKW", "oha"}


def test_a_second_look_never_overlaps_a_clip_that_is_there():
    counts = [1.0] * 7200
    for at in (3000, 3020, 5000):
        counts[at:at + 12] = [9.0] * 12
    taken = [(2925, 2985)]  # ends before the peak, but a clip of that peak begins 25 s earlier
    assert any(a < 2985 and 2925 < b for a, b, _ in find_moments(counts, 4))
    assert not any(a < 2985 and 2925 < b for a, b, _ in find_moments(counts, 4, taken))


@pytest.mark.parametrize("platform", ["kick", "twitch"])
def test_sampled_scan_agrees_with_the_full_chat(tmp_path, monkeypatch, platform):
    rng = random.Random(3)
    length = 6000
    chat = [(rng.uniform(0, length), f"u{rng.randrange(400)}", "x") for _ in range(length * 2)]
    for at in (1507, 3333, 5001):  # spikes that fall between samples
        chat += [(at + rng.uniform(0, 8), f"s{at}_{i}", "KEKW") for i in range(90)]
    chat.sort()

    def page(vod, offset, ctx):
        if platform == "kick":
            found = [m for m in chat if m[0] < offset + 1][-25:]
            return found, int(found[0][0]) + 1 if found else 0, offset + 1
        found = [m for m in chat if m[0] >= offset][:50]
        return found, offset, max(int(found[-1][0]), offset + 1) if found else offset + 15

    monkeypatch.setitem(moments.PAGES, platform, page)
    vod = Vod(platform, "", "", "", "", 0, length, "")
    log = ChatLog(tmp_path / "chat.jsonl")
    found = find_moments(scan_chat(vod, log, 3, Context()), 3)
    assert [any(a < at < b for a, b, _ in found) for at in (1507, 3333, 5001)] == [True] * 3
    again = ChatLog(tmp_path / "chat.jsonl")  # a restart reads the same pages back
    assert again.pages == log.pages


def test_the_first_moments_come_before_the_whole_chat_is_read(tmp_path, monkeypatch):
    length = 4 * 3600
    spikes = (2000, 6000, 13000)
    chat = [(at + i / 10, f"s{i}", "KEKW") for at in spikes for i in range(60)]
    read = []

    def page(vod, offset, ctx):
        read.append(offset)
        return [m for m in chat if offset <= m[0] < offset + 15], offset, offset + 15

    monkeypatch.setitem(moments.PAGES, "twitch", page)
    seen = []

    def early(counts, until, part):
        assert max(read) <= part * length and len(counts) == length
        seen.append([m for m in find_moments(counts, 3) if m[1] <= until])

    counts = scan_chat(Vod("twitch", "", "", "", "", 0, length, ""), ChatLog(tmp_path / "c"), 6, Context(), early=early)
    assert [len(m) for m in seen] == sorted(len(m) for m in seen) and len(seen[-1]) == 2
    assert seen[1][0][0] < 2000 < seen[1][0][1]
    assert set(seen[-1]) < set(find_moments(counts, 3))


def test_laughing_beats_a_busier_giveaway():
    giveaway = [(120.0 + i % 20, f"g{i}", "!katıl") for i in range(60)]
    reactions = ["[emote:1:kanalxd]", "ahahaha", "KEKW", "sjdkfjsk", "oha"] * 4
    fail = [(420.0 + i, f"f{i}", text) for i, text in enumerate(reactions)]
    spammer = [(720.0 + i, "s", "ahaha") for i in range(20)]  # one person is not an audience
    found = [(100, 140, 9.0), (400, 440, 3.0), (700, 740, 5.0)]
    assert funniest(found, giveaway + fail + spammer, 1) == [found[1]]
    assert laughter(fail, 400, 440) == 0.8 and laughter(spammer, 700, 740) < 0.2


@pytest.mark.parametrize("text", ["daha sonra", "abla bak", "sahne", "aşkım", "şahane", "mahalle", "kek yedik"])
def test_ordinary_words_are_not_laughter(text):
    assert not laughs(text)


def test_longer_streams_get_more_clips():
    assert [clip_count(h * 3600) for h in (0.5, 4, 7, 24)] == [6, 8, 14, 20]


def test_broken_last_line_is_skipped(tmp_path):
    path = tmp_path / "chat.jsonl"
    path.write_text('[15, [[1.0, "u", "x"]], 0, 16]\n[30, [[1.', "utf-8")
    assert list(ChatLog(path).pages) == [15]


def test_buckets_keep_the_peak():
    counts = [0.0] * 5000
    counts[2500:2510] = [9.0] * 10
    assert len(buckets(counts)) == 480 and max(buckets(counts)) > 8


def test_top_words_prefer_what_is_special_to_the_moment():
    chat = [(float(t), "u", "kanalemote") for t in range(0, 3000, 5)] + [(1000.0 + i, "u", "masa") for i in range(5)]
    assert top_words(chat, 1000, 1010)[0] == "masa"


def said(text, start, each=0.4):
    return [{"text": w, "start": start + i * each, "end": start + (i + 1) * each - 0.02} for i, w in enumerate(text.split())]


def test_heated_talk_is_a_moment():
    words = said("bugün hava çok güzel " * 300, 1000) + said("lan ne oluyor lan ulan amına " * 3, 2000) + said("lan", 3000)
    assert [a <= 2000 and b >= 2005 for a, b in find_talk(words, 5, "tr")] == [True]
    assert find_talk(words, 5, "tr", taken=[(1990, 2030)]) == [] and find_talk([], 5, "tr") == []
    silent = [(2000 + i, f"p{i}", "haksız") for i in range(10)]
    assert find_talk(words, 5, "tr", messages=silent) == []
    assert len(find_talk(words, 5, "tr", messages=[(t, who, "KEKW") for t, who, _ in silent])) == 1
    assert len(find_talk(words, 5, "tr", messages=silent[:5])) == 1  # too few to tell


def test_in_a_thin_chat_the_few_who_laugh_choose_the_talk():
    hot, funny = said("lan ulan lan ulan lan", 2000), said("lan ulan lan", 3000)
    few = [(3005.0, "a", "ahahaha"), (2005.0, "b", "haksız"), (2006.0, "a", "aynen")]
    assert find_talk(hot + funny, 1, "tr")[0][0] < 2003
    assert find_talk(hot + funny, 1, "tr", messages=few)[0][0] > 2900
    # a full chat has its say in `ignored`; there the most heated words go first, as before
    crowd = [(at + i, f"p{i}", "KEKW" if i < laughing else "oha") for at, laughing in ((2001, 5), (3001, 10)) for i in range(10)]
    assert find_talk(hot + funny, 1, "tr", messages=crowd)[0][0] < 2003


def test_a_clip_ends_after_the_sentence():
    joke = said("bu cümle klibin bittiği yerde sürüyor ve sonunda espri var.", 38)
    words = said("önce bir şey oldu", 8) + joke + said("sonra", 50)
    start, end = settle(9, 40, words, 80)
    assert start == pytest.approx(7.8) and end == pytest.approx(42.0 + 0.8, abs=0.3)
    assert settle(7.8, 47, words, 80)[1] == 47  # already silent
    assert settle(20, 60, [], 80) == (20, 60)
    assert settle(10, 67, [{"text": "a", "start": 7.5, "end": 66}], 80)[0] == 10  # already as long as it may be


def test_a_clip_does_not_grow_past_a_short():
    talk = said("hiç durmadan konuşan biri " * 60, 0)
    assert settle(10, 65, talk, 90) == (10, 65)


def test_the_streamers_decisions_move_the_share_of_speech_a_little():
    def clips(heard, **fields):
        return [{"heard": heard, "score": None if heard else 1.0, "state": "rejected", **fields}]

    assert moments.talk_share([]) == 0.5
    assert moments.talk_share(clips(True, reason="rights") * 30) == 0.5  # says nothing about finding moments
    assert 0.45 < moments.talk_share(clips(True, reason="dull") * 2) < 0.5
    assert moments.talk_share(clips(True, reason="dull") * 50) == 0.3
    assert moments.talk_share(clips(True, state="kept") * 50 + clips(False, reason="dull") * 50) == 0.7


LAUGHING = """KWKWLWLLWLW
AŞKDWŞDKWŞDKWŞDKWŞDKEŞDKWŞDKW
NSJSJSNSJSNSJWWHWHSJ
[emote:5747946:collectiblessadKEK]
[emote:37226:KEKW]
[emote:2356617:channelxd]
bayılcak şimdi sopdjgposd
Jsjwjwjkw ya sully yine sopa çıkarmasın
ashdahsghadhghadhgadg
ahhahahahahhahahah
asdfşgkjaşikdsfg
sjdkfjs
😂"""
SERIOUS = """ohhhhhhhhh
oww yeahhhhh
selammmmmmmmmmmssssssss
deliballlll
Yarma knkkkkk
ya KİCKKKKK
Aynen abi
JUMPSCARE YEDİK
horon iyileştirirrr
[emote:4148074:HYPERCLAP]
@asdfgh haklı"""


def test_laughing_is_told_from_stretched_words():
    assert [t for t in LAUGHING.splitlines() if not laughs(t)] == []
    assert [t for t in SERIOUS.splitlines() if laughs(t)] == []


def test_a_word_from_a_crowd_and_commands_are_no_reaction():
    crowd = [(100 + i, f"p{i}", "ben") for i in range(8)]
    kept = [(103, "a", "KEKW"), (104, "b", "ben"), (500, "c", "ben"), (105, "d", "nasıl ya")]
    assert reactions([*crowd, *kept, (106, "e", "!katıl")]) == [kept[0], kept[2], kept[3]]
    assert len(reactions([(100 + i, f"p{i}", "KEKW") for i in range(8)])) == 8
