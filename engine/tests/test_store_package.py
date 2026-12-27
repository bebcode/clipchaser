"""In the package from the Microsoft Store the program cannot change itself: the Store does that."""

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, notify, startup, updates


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "STORE", "BEBCODE.ClipChaser_0abc")
    app = api.create_app(start_worker=False)
    with TestClient(app, base_url="http://localhost") as c:
        yield c
    app.state.store.close()


def test_it_never_asks_for_versions_and_changes_nothing(client, monkeypatch):
    monkeypatch.setattr(updates, "latest", lambda: pytest.fail("asked GitHub"))
    monkeypatch.setattr(api.subprocess, "run", lambda *a, **k: pytest.fail("installed something"))
    now = client.post("/api/version/look").json()
    assert now["store"] and now["newest"] is None and not now["own"] and not now["one_click"]
    assert client.post("/api/update").status_code == 409
    assert client.post("/api/version").status_code == 409


def test_it_does_not_offer_to_open_with_the_computer(client, monkeypatch):
    monkeypatch.setattr(startup.sys, "platform", "win32")
    assert not startup.possible()


def test_a_notification_belongs_to_the_package(client, monkeypatch):
    shown = []
    monkeypatch.setattr(notify, "possible", lambda: True)
    monkeypatch.setattr(notify, "_register", lambda: pytest.fail("wrote to the registry"))
    monkeypatch.setattr(notify.subprocess, "Popen", lambda *a, **k: shown.append(k["env"]))
    config.save_profile(config.Profile(notify="tr"))
    notify.scan_ended("done", 2, "yayın")
    assert len(shown) == 1
