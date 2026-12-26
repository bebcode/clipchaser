import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, place, report, startup


@pytest.fixture
def usual(tmp_path, monkeypatch):
    usual = tmp_path / "usual"
    monkeypatch.setattr(config, "BASE", usual)
    monkeypatch.setattr(config, "DATA", usual)
    monkeypatch.setattr(config, "FIXED", False)
    return usual


@pytest.fixture
def app(usual):
    app = api.create_app(start_worker=False)
    app.state.then = []
    app.state.move.hand_over = app.state.then.append
    store, folder = app.state.store, app.state.worker.folder
    id = store.add("streams", {"platform": "file", "url": "", "title": "Şaka"})["id"]
    video = folder(id) / "source.mp4"
    video.write_bytes(b"video" * 1000)
    store.update("streams", id, file=str(video))
    (usual / "window").mkdir()
    (usual / "clipchaser.log").write_text("log")
    config.save_profile(config.Profile(name="Ali"))
    yield app
    app.state.store.close()


def panel(app):
    return TestClient(app, base_url="http://localhost")


def moved(app):
    for _ in range(200):
        if app.state.then or app.state.move.error:
            return
        time.sleep(0.02)
    raise AssertionError("the move did not end")


def test_everything_moves_and_the_old_folder_is_emptied_only_after_the_next_start(app, usual, tmp_path, monkeypatch):
    disk = tmp_path / "Öteki disk"
    disk.mkdir()
    client = panel(app)
    plan = client.post("/api/place/look", json={"path": str(disk)}).json()
    assert not plan["there"] and plan["need"] > 5000
    assert client.post("/api/place", json={"path": str(disk)}).status_code == 202
    moved(app)
    assert app.state.then == [place.again]
    assert client.post("/api/sample").json()["detail"] == "moving"  # it would be lost
    assert (usual / "clipchaser.db").exists()
    app.state.store.close()

    monkeypatch.setattr(config, "DATA", config._chosen())
    assert disk / "ClipChaser" == config.DATA
    after = api.create_app(start_worker=False)
    stream = after.state.store.list("streams")[0]
    assert stream["title"] == "Şaka" and Path(stream["file"]).read_bytes() == b"video" * 1000
    assert Path(stream["file"]).is_relative_to(config.DATA) and config.load_profile().name == "Ali"
    assert sorted(p.name for p in usual.iterdir()) == ["clipchaser.log", "location.txt", "window"]
    assert (usual / "location.txt").read_text("utf-8-sig") == str(config.DATA)
    after.state.store.close()


def test_a_move_that_fails_changes_nothing(app, usual, tmp_path, monkeypatch):
    disk = tmp_path / "disk"
    disk.mkdir()

    def broken(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(place.shutil, "copy2", broken)
    client = panel(app)
    client.post("/api/place", json={"path": str(disk)})
    moved(app)
    assert client.get("/api/place").json() == {"progress": None, "error": "disk_full"}
    assert not list(disk.iterdir()) and not (usual / "location.txt").exists()
    assert client.post("/api/sample").status_code == 201


def test_a_file_that_is_still_open_does_not_stop_the_start(app, usual, tmp_path, monkeypatch):
    new = tmp_path / "new"
    new.mkdir()
    (new / "clipchaser.db").touch()
    place._write(new, usual)
    monkeypatch.setattr(config, "DATA", new)
    with monkeypatch.context() as windows:
        def in_use(self, missing_ok=False):
            raise PermissionError(13, "used by another process")

        windows.setattr(Path, "unlink", in_use)
        place.empty_old()
    assert (usual / "clipchaser.db").exists()
    app.state.store.close()  # Windows does not delete it before
    place.empty_old()  # the next start
    assert not (usual / "clipchaser.db").exists()


def test_streams_that_are_already_there_are_opened_and_nothing_is_deleted(app, usual, tmp_path):
    other = tmp_path / "old computer"
    other.mkdir()
    (other / "clipchaser.db").touch()
    client = panel(app)
    assert client.post("/api/place/look", json={"path": str(other)}).json()["there"]
    client.post("/api/place", json={"path": str(other)})
    moved(app)
    assert config._chosen() == other
    place.empty_old()
    assert (usual / "streams").exists() and (usual / "clipchaser.db").exists()


@pytest.mark.parametrize("path, error", [
    ("relative", "place_missing"), ("{tmp}/nowhere", "place_missing"), ("{tmp}/usual", "place_same"),
    ("{tmp}/usual/streams", "place_inside"), ("{tmp}/full", "place_taken"),
    (str(Path(place.__file__).parent), "place_inside")])
def test_folders_that_would_lose_something_are_refused(app, tmp_path, path, error):
    (tmp_path / "full" / "ClipChaser").mkdir(parents=True)
    (tmp_path / "full" / "ClipChaser" / "photo.jpg").touch()
    answer = panel(app).post("/api/place/look", json={"path": path.replace("{tmp}", str(tmp_path))})
    assert (answer.status_code, answer.json()["detail"]) == (422, error)


def test_nothing_moves_while_something_is_being_made(app, tmp_path):
    app.state.worker.enqueue("scan", "s")
    assert panel(app).post("/api/place", json={"path": str(tmp_path)}).json()["detail"] == "update_waits"


def test_whoever_set_the_folder_from_outside_decides(app, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FIXED", True)
    client = panel(app)
    assert not client.get("/api/health").json()["can_move"]
    assert client.post("/api/place/look", json={"path": str(tmp_path)}).json()["detail"] == "place_fixed"


def test_a_report_names_nobody(app, monkeypatch):
    home = str(Path.home())
    (config.BASE / "clipchaser.log").write_text(
        f"error in {home}{os.sep}x\nC:\\Users\\Ayşe\\AppData\\y C:\\\\Users\\\\Ayşe\\\\z https://kick.com/ayse/videos/1", "utf-8")
    app.state.store.add("tasks", {"kind": "scan", "stream_id": "s", "state": "failed", "error": "offline"})
    text = panel(app).get("/api/report").json()["text"]
    assert "scan: offline" in text and "AppData" in text
    assert "Ayşe" not in text and "kick.com" not in text and home not in text
    assert report.private("") == ""


def test_it_ends_for_the_setup_only_when_nobody_uses_it(app):
    ended = []
    app.state.end = lambda: ended.append(1)
    client = panel(app)
    app.state.worker.enqueue("scan", "s")
    assert client.post("/api/quit").status_code == 409 and not ended
    for task in app.state.store.list("tasks"):
        app.state.store.update("tasks", task["id"], state="done")
    assert client.post("/api/quit").status_code == 204 and ended


def test_opening_with_the_computer_is_asked_once(app, monkeypatch):
    switched = []
    monkeypatch.setattr(startup, "possible", lambda: True)
    monkeypatch.setattr(startup, "switch", switched.append)
    client = panel(app)
    assert not client.get("/api/profile").json()["startup_asked"]
    assert client.put("/api/startup", json={"on": False}).status_code == 204
    assert switched == [False] and client.get("/api/profile").json()["startup_asked"]


@pytest.mark.skipif(not startup.possible(), reason="Windows only")
def test_windows_opens_it_with_the_computer():
    import winreg

    before = startup.on()
    try:
        startup.switch(True)
        assert startup.on()
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, startup.SWITCH) as key:  # switched off in the Task Manager
            winreg.SetValueEx(key, startup.NAME, 0, winreg.REG_BINARY, b"\x03" + bytes(11))
        assert not startup.on()
        startup.switch(True)
        assert startup.on()
        startup.switch(False)
        assert not startup.on()
    finally:
        startup.switch(before)
