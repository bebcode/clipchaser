"""What happens on a computer that is not perfect."""

import json
import time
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
