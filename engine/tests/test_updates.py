import hashlib
import io
import json
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, updates


def program(*names):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in names:
            z.writestr(f"ClipChaser/{name}", b"x" * 50_000)
    return out.getvalue()


ZIP = program("ClipChaser.bat", updates.UPDATER)
NAME = "ClipChaser-99.0.0.zip"


@pytest.fixture
def github(tmp_path, monkeypatch):
    (tmp_path / "program" / "engine").mkdir(parents=True)
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(updates, "HOME", tmp_path / "program")
    monkeypatch.setattr(updates, "NEXT", tmp_path / "program" / ".uv" / "next")
    monkeypatch.setattr(updates, "installed", lambda: True)
    monkeypatch.setattr(updates, "install_parts", lambda home: None)
    monkeypatch.setattr(updates.subprocess, "run", lambda *a, **k: updates.subprocess.CompletedProcess(a, 0, b"", b""))
    release = {"tag_name": "v99.0.0", "assets": [
        {"name": "ClipChaser-Setup.exe"},
        {"name": NAME, "browser_download_url": f"{updates.FILES}v99.0.0/{NAME}",
         "digest": "sha256:" + hashlib.sha256(ZIP).hexdigest()}]}
    asked, files = [], {"zip": ZIP}

    def urlopen(request, timeout):
        asked.append(request.full_url)
        body = json.dumps(release).encode() if request.full_url == updates.LATEST else files["zip"]
        answer = io.BytesIO(body)
        answer.headers = {"Content-Length": str(len(body))}
        return answer

    monkeypatch.setattr(updates.urllib.request, "urlopen", urlopen)
    return release, asked, files


def start(given):
    app = api.create_app(start_worker=False)
    app.state.updates.hand_over = lambda *a: given.append(a)
    app.state.given = given
    return app


@pytest.fixture
def app(github):
    app = start([])
    yield app
    app.state.store.close()


@pytest.fixture
def client(app):
    return TestClient(app, base_url="http://localhost")


def until(check):
    for _ in range(300):
        if check():
            return
        time.sleep(0.02)
    raise AssertionError("it did not happen")


def test_one_click_fetches_tries_and_hands_over(app, client, github):
    news = client.get("/api/version").json()
    assert news["newest"] == "99.0.0" and news["one_click"] and not news["ready"]
    assert client.get("/api/version").json() == news and github[1] == [updates.LATEST]  # asked once
    assert client.post("/api/version").status_code == 202
    until(lambda: app.state.given)
    updater, reopen = app.state.given[0]
    assert updater.name == updates.UPDATER and updater.exists() and reopen == "window"
    assert updates._read(updates.MARK) == "99.0.0"


def test_it_is_prepared_while_clipchaser_is_in_use_and_installed_later(app, client, github):
    news = app.state.updates
    news.look()
    news.prepare(lambda: True)
    until(lambda: news.progress is None)
    assert client.get("/api/version").json()["ready"] and not app.state.given and not updates._read(updates.MARK)
    assert client.post("/api/version").status_code == 202  # at once, without another download
    assert app.state.given and github[1].count(github[0]["assets"][1]["browser_download_url"]) == 1


def test_work_that_began_meanwhile_is_not_stopped(app, github):
    news = app.state.updates
    news.look()
    news.prepare(lambda: False, wanted=True)
    until(lambda: news.progress is None)
    assert news.ready == "99.0.0" and not app.state.given


def test_a_file_that_was_not_released_is_never_started(app, client, github):
    github[0]["assets"][1]["digest"] = "sha256:" + "0" * 64
    assert client.post("/api/version").status_code == 202
    until(lambda: app.state.updates.progress is None)
    assert not app.state.given and not list(updates.NEXT.iterdir())
    news = client.get("/api/version").json()
    assert news["error"] == "update_file" and news["tell"] == {"error": "update_file"}
    assert client.get("/api/version").json()["tell"] is None  # said once


@pytest.mark.parametrize("trouble, code", [
    (updates.UpdateError("setup_disk"), "setup_disk"), (OSError(28, "full"), "disk_full"),
    (TimeoutError("timed out"), "update_download"), (PermissionError(13, "no", "file"), "update_unknown")])
def test_what_goes_wrong_has_its_own_code_and_the_version_in_use_stays(app, client, monkeypatch, trouble, code):
    def fail(home):
        raise trouble

    monkeypatch.setattr(updates, "install_parts", fail)
    client.post("/api/version")
    until(lambda: app.state.updates.progress is None)
    assert client.get("/api/version").json()["error"] == code and not app.state.given


def test_a_version_that_does_not_run_here_is_not_installed(app, client, monkeypatch):
    monkeypatch.setattr(updates.subprocess, "run", lambda *a, **k: updates.subprocess.CompletedProcess(a, 1, b"", b"no"))
    client.post("/api/version")
    until(lambda: app.state.updates.progress is None)
    assert app.state.updates.error == "update_trial" and not app.state.given


@pytest.mark.parametrize("change", [{"browser_download_url": f"https://example.com/{NAME}"}, {"digest": None}])
def test_only_our_own_release_can_be_installed(client, github, change):
    github[0]["assets"][1].update(change)
    news = client.get("/api/version").json()
    assert news["newest"] == "99.0.0" and not news["one_click"]
    assert client.post("/api/version").status_code == 409


def test_it_waits_for_work(app, client):
    app.state.worker.enqueue("scan", "s")
    assert client.post("/api/version").json()["detail"] == "update_waits"


@pytest.mark.parametrize("left, news", [
    ((updates.DONE,), {"tell": {"updated": updates.__version__}, "error": None}),
    ((updates.MARK,), {"tell": {"error": "update_install"}, "error": "update_install"})])
def test_after_the_setup_it_says_how_it_went(github, left, news):
    for name in left:
        (updates.HOME / "engine" / name).write_text("99.0.0")
    app = start([])
    now = TestClient(app, base_url="http://localhost").get("/api/version").json()
    assert {k: now[k] for k in news} == news
    app.state.store.close()
    again = start([])  # the next start is quiet
    assert not again.state.updates.tell
    assert updates._read(updates.GIVEN_UP) == ("99.0.0" if left == (updates.MARK,) else "")
    again.state.store.close()


class Minutes:
    """The clock of watch(): every wait is over at once, until there are no minutes left."""

    def __init__(self, count, news):
        self.count, self.news = count, news

    def wait(self, _):
        until(lambda: self.news.progress is None or self.news.hand_over is None)
        self.count -= 1
        return self.count < 0


@pytest.mark.parametrize("wanted, idle, unseen, given_up, ready, installs", [
    (True, True, True, "", True, 1),
    (True, True, False, "", True, 0),  # a window is open: only prepared
    (True, False, True, "", False, 0),  # a scan goes on
    (False, True, True, "", False, 0),  # switched off
    (True, True, True, "99.0.0", False, 0),  # could not be installed before
])
def test_it_keeps_itself_up_to_date(app, wanted, idle, unseen, given_up, ready, installs):
    news = app.state.updates
    if given_up:
        (updates.HOME / "engine" / updates.GIVEN_UP).write_text(given_up)
    news.closing = Minutes(updates.QUIET + 5, news)
    news.watch(lambda: wanted, lambda: idle, lambda: unseen)
    assert bool(news.ready) == ready and [r for _, r in app.state.given] == ["background"] * installs


@pytest.mark.parametrize("said, code", [
    ("405\n", "setup_gpu"), ("401", "setup_connection"), ("999", "setup_unknown"), ("", None)])
def test_parts_that_are_missing_are_known(client, said, code):
    (updates.HOME / "engine" / updates.TROUBLE).write_text(said)
    assert client.get("/api/version").json()["parts"] == code


def test_missing_parts_can_be_fetched_again(app, client, monkeypatch):
    (updates.HOME / "engine" / updates.TROUBLE).write_text("405")
    done = []
    monkeypatch.setattr(updates, "install_parts", lambda *a: done.append(a))
    assert client.post("/api/parts").status_code == 202
    until(lambda: done and not app.state.updates.fixing)
    assert client.get("/api/version").json()["tell"] == {"fixed": True}


def test_without_the_main_parts_it_ends_and_opens_again(app, client):
    (updates.HOME / "engine" / updates.TROUBLE).write_text("403")
    ended = []
    app.state.updates.repair = lambda: ended.append(True)
    assert client.post("/api/parts").status_code == 202 and ended


@pytest.mark.parametrize("tag", ["v1.0.0", f"v{updates.__version__}", "nightly"])
def test_nothing_is_said_without_a_newer_version(client, github, tag):
    github[0]["tag_name"] = tag
    assert client.get("/api/version").json()["newest"] is None


def test_versions_are_compared_as_numbers():
    assert updates.number("1.10.0") > updates.number("1.9.3") > updates.number("nightly")


def test_the_button_asks_at_once(client, github, monkeypatch):
    client.get("/api/version")
    assert client.post("/api/version/look").json()["newest"] == "99.0.0" and len(github[1]) == 2

    answer, slow = updates.urllib.request.urlopen, [TimeoutError()]

    def second_time(*args, **kwargs):
        if slow:
            raise slow.pop()
        return answer(*args, **kwargs)

    monkeypatch.setattr(updates.urllib.request, "urlopen", second_time)
    assert client.post("/api/version/look").status_code == 200

    def offline(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(updates.urllib.request, "urlopen", offline)
    assert client.post("/api/version/look").json()["detail"] == "no_news"
    assert client.get("/api/version").status_code == 200
