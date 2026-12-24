import xml.dom.minidom as xml

import pytest

from clipchaser import config, notify, worker
from clipchaser.store import Store


@pytest.fixture
def shown(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    out = []
    monkeypatch.setattr(notify, "possible", lambda: True)
    monkeypatch.setattr(notify, "_register", lambda: None)
    monkeypatch.setattr(notify.subprocess, "Popen", lambda command, env, **k: out.append((command, env["CLIPCHASER_TOAST"])))
    return out


def test_nothing_is_shown_before_the_streamer_said_yes(shown):
    notify.scan_ended("done", 3, "yayin")
    assert shown == []
    config.save_profile(config.Profile(notify="tr"))
    notify.scan_ended("done", 3, "yayin")
    assert "3 an bulundu" in shown[0][1]


def test_a_title_stays_text(shown):
    config.save_profile(config.Profile(notify="en"))
    title = """</text><action/> & "$(calc)" '; calc"""
    notify.scan_ended("done", 2, title)
    command, toast = shown[0]
    texts = xml.parseString(toast).getElementsByTagName("text")
    assert [t.firstChild.data for t in texts] == ["Moments found: 2", title]
    assert not any("calc" in part for part in command)


def test_only_a_real_scan_that_ended_is_told(shown, tmp_path):
    config.save_profile(config.Profile(notify="tr"))
    store = Store(tmp_path / "a.db")
    w = worker.Worker(store, lambda e: None)

    def end(state, **stream):
        id = store.add("streams", {"title": "yayin", **stream})["id"]
        w._tell(store.add("tasks", {"kind": "scan", "stream_id": id, "state": state})["id"])

    end("cancelled")
    end("done", sample=True)
    assert shown == []
    end("done")
    end("failed")
    assert ["bulunamadı" in shown[0][1], "tamamlanamadı" in shown[1][1]] == [True, True]
    store.close()


def test_the_messages_exist_in_both_languages():
    assert notify.TEXTS["tr"].keys() == notify.TEXTS["en"].keys()
