import threading
import time

import pytest

from clipchaser import sources
from clipchaser.media import Cancelled, Context

UID = "01a29ecd-d010-7941-b437-5823273abd2f"


@pytest.mark.parametrize(("url", "want"), [
    (f"https://kick.com/Kanal/videos/{UID}", ("kick", f"https://kick.com/kanal/videos/{UID}")),
    (f" http://www.kick.com/a-b/videos/{UID}?t=5 ", ("kick", f"https://kick.com/a-b/videos/{UID}")),
    (f"m.kick.com/kanal/videos/{UID}", ("kick", f"https://kick.com/kanal/videos/{UID}")),
    ("twitch.tv/videos/123", ("twitch", "https://www.twitch.tv/videos/123")),
    ("https://m.twitch.tv/videos/123?t=1h", ("twitch", "https://www.twitch.tv/videos/123")),
    ("https://twitch.tv/kanal/v/123", ("twitch", "https://www.twitch.tv/videos/123")),
])
def test_links(url, want):
    assert sources.normalise(url) == want


@pytest.mark.parametrize("url", ["", "kick.com/kanal", "https://evil.com/?https://kick.com/a/videos/" + UID, "file:///c:/x",
                                 f"https://kick.com.evil.com/a/videos/{UID}"])
def test_bad_links(url):
    with pytest.raises(sources.SourceError, match="bad_link"):
        sources.normalise(url)


def test_old_kick_ids_are_matched_by_start_time(monkeypatch):
    old = "0ffab1f6-b6dd-40f9-998d-7bc1176842d8"
    monkeypatch.setattr(sources, "request_json",
                        lambda url, pace, **_: [{"start_time": "2026-12-09 16:30:14", "video": {"uuid": old}}])
    monkeypatch.setattr(sources, "_kick_videos", lambda slug: [{"id": UID, "start_time": "2026-12-09T16:30:14Z"}])
    assert sources._kick_current_id("kanal", old) == UID
    assert sources._kick_current_id("kanal", UID) == UID


def test_format_choice():
    formats = [{"url": "a", "height": 1080, "vcodec": "avc1.64", "acodec": "mp4a", "fps": 60},
               {"url": "b", "height": 1440, "vcodec": "avc1.64", "acodec": "mp4a"},
               {"url": "c", "height": 1080, "vcodec": "hvc1", "acodec": "mp4a"}, {"url": "d", "acodec": "mp4a", "vcodec": "none"}]
    assert sources.pick_format(formats) == "a" and sources.pick_format([]) is None


def test_kick_page_drops_the_half_second_at_its_start(monkeypatch):
    vod = sources.Vod("kick", "", "", "", "7", sources.iso_time("2026-12-09T16:00:00Z"), 100, "")
    messages = [{"created_at": f"2026-12-09T16:00:{s:02d}Z", "user_id": s, "content": "x"} for s in (12, 9, 5)]
    monkeypatch.setattr(sources, "request_json", lambda *a, **k: {"data": {"messages": messages}})
    found, first, end = sources.kick_page(vod, 12, Context())
    assert [m[0] for m in found] == [5, 9, 12] and (first, end) == (6, 13)


def test_cancelling_does_not_wait_for_the_request_pace():
    pace, ctx = sources.Pace(0.01, 1), Context()
    pace.wait(ctx)
    threading.Timer(0.1, ctx.stop.set).start()
    began = time.monotonic()
    with pytest.raises(Cancelled):
        pace.wait(ctx)  # its turn would come in 100 s
    assert time.monotonic() - began < 2
