"""What happens on a computer that is not perfect."""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.requests import ClientDisconnect

from clipchaser import api, config, worker
from clipchaser.media import part_of


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(api, "user_downloads_path", lambda: tmp_path / "downloads")
    monkeypatch.setattr(api, "show_folder", lambda folder: None)
    app = api.create_app(start_worker=False)
    yield app
    app.state.store.close()


@pytest.mark.parametrize("text, name", [
    ('{"name": "RRa', ""), ("[]", ""), (json.dumps({"name": "Ali", "model": "from-2030"}), "Ali")])
def test_settings_that_cannot_be_read_do_not_stop_the_program(app, text, name):
    (config.DATA / "profile.json").write_text(text, "utf-8")
    client = TestClient(app, base_url="http://localhost")
    assert client.get("/api/profile").json()["name"] == name
    assert (config.DATA / "profile.broken.json").read_text("utf-8") == text
    assert config.load_profile().model == "large-v3-turbo"


def test_a_full_disk_is_said_before_the_work(app, monkeypatch):
    monkeypatch.setattr(worker.shutil, "disk_usage", lambda path: SimpleNamespace(free=worker.ROOM - 1))
    work, store = app.state.worker, app.state.store
    work.start()
    task = work.enqueue("render", "s", "c")
    for _ in range(100):
        if store.get("tasks", task["id"])["state"] == "failed":
            break
        time.sleep(0.02)
    assert store.get("tasks", task["id"])["error"] == "disk_full"
    work.close()


def test_finished_clips_are_saved_together_and_never_over_another_file(app, tmp_path):
    store, work = app.state.store, app.state.worker
    stream = store.add("streams", {"platform": "kick", "title": "Gece: 1/2"})["id"]
    for text in ("one", "two"):
        clip = store.add("clips", {"stream_id": stream, "start": 1, "state": "kept", "title": "Aynı ad",
                                   "output": {"revision": 0}, "edit": {"hook": ""}})
        (work.folder(stream, clip["id"]) / "clip.mp4").write_text(text)
    store.add("clips", {"stream_id": stream, "start": 2, "state": "new", "title": "", "output": None, "edit": {"hook": ""}})
    client = TestClient(app, base_url="http://localhost")
    for _ in range(2):  # the second time nothing is added
        assert client.post(f"/api/streams/{stream}/save").json()["saved"] == 2
        out = tmp_path / "downloads" / "ClipChaser" / "Gece  1 2"
        assert {f.name: f.read_text() for f in out.iterdir()} in (
            {"Aynı ad.mp4": "one", "Aynı ad (2).mp4": "two"},)


def test_names_that_windows_does_not_take():
    assert api.clean('a/b: "c"?.') == "a b   c" and api.clean("...") == ""


def test_two_clicks_add_a_stream_once(app, monkeypatch):
    find = app.state.store.list

    def slow(*args):
        found = find(*args)
        time.sleep(0.05)
        return found

    monkeypatch.setattr(app.state.store, "list", slow)
    client = TestClient(app, base_url="http://localhost")
    with ThreadPoolExecutor(4) as pool:
        ids = {r.json()["id"] for r in pool.map(
            lambda _: client.post("/api/streams", json={"url": "https://www.twitch.tv/videos/123456"}), range(4))}
    assert len(ids) == 1 and len(find("streams")) == 1


def test_settings_survive_many_writers(app):
    def add(n):
        client = TestClient(app, base_url="http://localhost")
        return client.post("/api/profile/dictionary", json={"write": f"Kelime{n}"}).status_code

    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(add, range(40))) == {200}
    assert len(config.load_profile().dictionary) == 40


def test_an_error_around_a_task_does_not_stop_the_later_ones(app, monkeypatch):
    work, ran = app.state.worker, []
    monkeypatch.setattr(worker.Worker, "_check", lambda self, task, ctx: ran.append(task["clip_id"]))
    send, failed = work.publish, []

    def publish(event):
        if not failed and event.get("task", {}).get("state") == "running":
            failed.append(event)
            raise RuntimeError("the panel is gone")
        send(event)

    work.publish = publish
    work.start()
    work.enqueue("check", "s", "first")
    work.enqueue("check", "s", "second")
    end = time.monotonic() + 5
    while "second" not in ran and time.monotonic() < end:
        time.sleep(0.01)
    work.close()
    assert "second" in ran


def test_a_copy_keeps_what_the_streamer_did(app, tmp_path):
    store, work = app.state.store, app.state.worker
    clip = store.add("clips", {"stream_id": "s", "start": 1, "state": "kept", "title": "", "ready": True, "revision": 3,
                               "output": {"revision": 3}, "edit": worker.new_edit(0, 30)})
    for name in ("src.mp4", "poster.jpg"):
        (work.folder("s", clip["id"]) / name).write_text("x")
    copy = work.copy_clip(clip)
    assert copy["revision"] == 3 and copy["output"] is None and copy["version"] == 2  # not taken for an untouched one


def test_a_panel_that_left_at_once_is_not_counted(app):
    listen = next(r.endpoint for r in app.routes if getattr(r, "path", "") == "/api/events")
    asyncio.run(listen(None))
    assert not app.state.in_use()


def test_a_panel_that_leaves_during_a_line_is_not_counted(app):
    listen = next(r.endpoint for r in app.routes if getattr(r, "path", "") == "/api/events")

    async def leave():
        async def send(message):
            if message["type"] == "http.response.body":
                assert app.state.in_use()
                raise OSError

        answer = await listen(None)
        with pytest.raises((OSError, ClientDisconnect)):
            await answer({"type": "http", "asgi": {"spec_version": "2.4"}}, None, send)
        return answer, app.state.in_use()  # still held, so Python has not cleaned up for us

    assert asyncio.run(leave())[1] is False


def test_the_finished_videos_of_every_stream_are_together(app, tmp_path):
    store = app.state.store
    for n, title in enumerate(("Bir", "İki")):
        store.add("streams", {"id": title, "title": title, "platform": "kick"})
        store.add("clips", {"id": f"c{n}", "stream_id": title, "start": 5, "state": "kept", "title": "", "revision": 0,
                            "ready": True, "transcribed": True, "output": {"at": n, "revision": 0},
                            "edit": {**worker.new_edit(0, 30), "hook": "NE\nOLDU"}})
    store.add("clips", {"stream_id": "Bir", "start": 9, "state": "kept", "title": "", "revision": 0, "output": None,
                        "edit": worker.new_edit(0, 30)})
    client = TestClient(app, base_url="http://localhost")
    assert [(v["id"], v["stream"], v["title"], v["shared_at"]) for v in client.get("/api/videos").json()] == [
        ("c1", "İki", "NE OLDU", None), ("c0", "Bir", "NE OLDU", None)]
    assert client.patch("/api/clips/c0", json={"shared": True}).json()["shared_at"]
    assert client.patch("/api/clips/c0", json={"title": "Ad"}).json()["shared_at"]  # anything else leaves it alone
    for n, title in enumerate(("Bir", "İki")):
        (app.state.worker.folder(title, f"c{n}") / "clip.mp4").write_text(str(n))
    assert client.post("/api/videos/save").json()["saved"] == 1  # the other one is shared already
    assert [f.name for f in (tmp_path / "downloads" / "ClipChaser").rglob("*.mp4")] == ["NE OLDU.mp4"]
    assert client.patch("/api/clips/c0", json={"shared": False}).json()["shared_at"] is None
    assert client.post("/api/videos/save").json()["folder"] == str(tmp_path / "downloads" / "ClipChaser")


def test_what_a_crash_left_half_written_is_not_touched_again(app):
    folder = app.state.worker.folder("s", "c")
    assert part_of(folder / "clip.mp4") != part_of(folder / "clip.mp4")  # the old ffmpeg may still be writing
    for name in ("src.mp4", "clip.mp4", part_of(folder / "clip.mp4").name, "src.part.mp4"):
        (folder / name).write_text("x")
    app.state.worker.start()
    app.state.worker.close()
    assert sorted(f.name for f in folder.iterdir()) == ["clip.mp4", "src.mp4"]
