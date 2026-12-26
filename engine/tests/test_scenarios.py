"""What happens on a computer that is not perfect."""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, worker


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
