"""What the README and the settings promise about people's data."""

import shutil

import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, moments


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)


def panel():
    return TestClient(api.create_app(start_worker=False), base_url="http://localhost")


def test_other_sites_cannot_show_or_read_the_panel():
    with panel() as client:
        for dest in ("iframe", "image", "video", "empty"):
            answer = client.get("/api/profile", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Dest": dest})
            assert answer.status_code == 403
        link = client.get("/api/profile", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Dest": "document"})
        assert link.status_code == 200
        assert "frame-ancestors 'none'" in link.headers["content-security-policy"]
        assert client.get("/api/profile", headers={"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "empty"}).status_code == 200


def test_a_file_that_was_in_use_is_deleted_at_the_next_start(monkeypatch):
    with panel() as client:
        store = client.app.state.store
        gone, stays = (store.add("streams", {"platform": "file"})["id"] for _ in range(2))
        for id in (gone, stays):
            (client.app.state.worker.folder(id) / "source.mp4").touch()
        with monkeypatch.context() as busy:
            busy.setattr(shutil, "rmtree", lambda *a, **k: None)
            assert client.delete(f"/api/streams/{gone}").status_code == 204
        assert (config.DATA / "streams" / gone / "source.mp4").exists()
    with panel():
        assert not (config.DATA / "streams" / gone).exists()
        assert (config.DATA / "streams" / stays / "source.mp4").exists()


def test_viewers_become_numbers_and_the_counts_stay(tmp_path):
    log = moments.ChatLog(tmp_path / "chat.jsonl")
    log.path.write_text("")
    log.pages = {10: ([(1.0, "884213", "KEKW"), (1.2, "884213", "gg"), (2.0, "771", "@ali KEKW")], 0, 11),
                 20: ([(12.0, "771", "@ali KEKW")], 11, 21)}
    counts = log.counts(21)
    log.forget_people()
    again = moments.ChatLog(log.path)
    assert again.counts(21) == log.counts(21) == counts
    assert "884213" not in log.path.read_text("utf-8") and "771" not in log.path.read_text("utf-8")
    assert moments.top_words(again.messages(), 0, 20) == ["KEKW"]
