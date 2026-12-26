import hashlib
import io
import json
import time

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, updates

SETUP = b"the setup program" * 50_000


class Answer(io.BytesIO):
    headers = {"Content-Length": str(len(SETUP))}


@pytest.fixture
def github(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(updates, "installed", lambda: True)
    release = {"tag_name": "v99.0.0", "assets": [
        {"name": "ClipChaser-99.0.0.zip"},
        {"name": updates.SETUP, "browser_download_url": f"{updates.FILES}v99.0.0/{updates.SETUP}",
         "digest": "sha256:" + hashlib.sha256(SETUP).hexdigest()}]}
    asked = []

    def urlopen(request, timeout):
        asked.append(request.full_url)
        return Answer(json.dumps(release).encode() if request.full_url == updates.LATEST else SETUP)

    monkeypatch.setattr(updates.urllib.request, "urlopen", urlopen)
    return release, asked


@pytest.fixture
def app(github):
    app = api.create_app(start_worker=False)
    app.state.given = []
    app.state.updates.hand_over = app.state.given.append
    yield app
    app.state.store.close()


def done(app):
    for _ in range(200):
        if app.state.given or app.state.updates.failed:
            return
        time.sleep(0.02)
    raise AssertionError("the update did not end")


def test_one_click_downloads_and_hands_over(app, github):
    client = TestClient(app, base_url="http://localhost")
    news = client.get("/api/version").json()
    assert news["newest"] == "99.0.0" and news["one_click"]
    assert client.get("/api/version").json() == news and github[1] == [updates.LATEST]  # asked once
    assert client.post("/api/version").status_code == 202
    done(app)
    assert app.state.given[0].read_bytes() == SETUP
    assert client.post("/api/version").json()["detail"] == "busy"


def test_a_file_that_was_not_released_is_never_started(app, github):
    github[0]["assets"][1]["digest"] = "sha256:" + "0" * 64
    client = TestClient(app, base_url="http://localhost")
    assert client.post("/api/version").status_code == 202
    done(app)
    assert not app.state.given and not list(app.state.updates.folder.iterdir())
    news = client.get("/api/version").json()
    assert news["failed"] and news["progress"] is None


@pytest.mark.parametrize("change", [{"browser_download_url": "https://example.com/ClipChaser-Setup.exe"}, {"digest": None}])
def test_only_our_own_release_can_be_installed(app, github, change):
    github[0]["assets"][1].update(change)
    client = TestClient(app, base_url="http://localhost")
    news = client.get("/api/version").json()
    assert news["newest"] == "99.0.0" and not news["one_click"]
    assert client.post("/api/version").status_code == 409


def test_it_waits_for_work(app):
    app.state.worker.enqueue("scan", "s")
    client = TestClient(app, base_url="http://localhost")
    assert client.post("/api/version").json()["detail"] == "update_waits"


@pytest.mark.parametrize("tag", ["v1.0.0", f"v{updates.__version__}", "nightly"])
def test_nothing_is_said_without_a_newer_version(app, github, tag):
    github[0]["tag_name"] = tag
    assert TestClient(app, base_url="http://localhost").get("/api/version").json()["newest"] is None


def test_offline_nothing_happens(app, monkeypatch):
    def offline(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(updates.urllib.request, "urlopen", offline)
    assert TestClient(app, base_url="http://localhost").get("/api/version").json()["newest"] is None


def test_versions_are_compared_as_numbers():
    assert updates.number("1.10.0") > updates.number("1.9.3") > updates.number("nightly")


def test_the_button_asks_at_once(app, github, monkeypatch):
    client = TestClient(app, base_url="http://localhost")
    client.get("/api/version")
    assert client.post("/api/version/look").json()["newest"] == "99.0.0" and len(github[1]) == 2

    def offline(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(updates.urllib.request, "urlopen", offline)
    assert client.post("/api/version/look").json()["detail"] == "no_news"
