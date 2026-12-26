import time

import pytest

from clipchaser import config, follow, sources


@pytest.fixture
def channel(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    videos = [{"url": "old", "started": 1000.0, "duration": 60}]
    monkeypatch.setattr(sources, "list_channel", lambda url: list(videos))
    return videos


def test_only_new_and_finished_streams_are_added_once(channel):
    added = []
    follower = follow.Follower(lambda v: added.append(v["url"]))
    follower.check()  # nothing is followed yet
    assert follower.follow("https://www.Kick.com/Name/videos")["channel"] == "kick.com/name"
    follower.check()
    assert added == []
    now = time.time()
    channel += [{"url": "new", "started": now - 9000, "duration": 3600}, {"url": "live", "started": now - 5000, "duration": 4990}]
    follower.check()
    follower.check()
    assert added == ["new"]
    channel[-1]["started"] -= 700  # it has ended
    follower.check()
    assert added == ["new", "live"]


def test_after_a_long_break_only_the_newest_and_nothing_once_stopped(channel):
    added = []
    follower = follow.Follower(lambda v: added.append(v["url"]))
    follower.follow("kick.com/name")
    channel += [{"url": str(i), "started": 2000.0 + i, "duration": 9} for i in range(6)]
    follower.check()
    assert added == ["3", "4", "5"]
    follower.stop()
    channel.append({"url": "later", "started": 5000.0, "duration": 9})
    follower.check()
    assert added == ["3", "4", "5"] and follower.now() is None


def test_a_site_that_does_not_answer_is_asked_again_later(channel, monkeypatch):
    follower = follow.Follower(lambda v: None)
    before = follower.follow("kick.com/name")

    def down(url):
        raise sources.SourceError("unreachable")

    monkeypatch.setattr(sources, "list_channel", down)
    follower.check()
    assert follower.now() == before


def test_an_answer_nobody_expected_does_not_end_the_following(channel, monkeypatch):
    follower, asked = follow.Follower(lambda v: None), []
    follower.follow("kick.com/name")

    def changed(url):
        asked.append(url)
        raise KeyError("a site that was rebuilt")

    monkeypatch.setattr(sources, "list_channel", changed)
    monkeypatch.setattr(follow, "EVERY", 0.01)
    follower.start()
    end = time.monotonic() + 5
    while len(asked) < 2 and time.monotonic() < end:
        time.sleep(0.01)
    follower.pause()
    assert len(asked) >= 2
