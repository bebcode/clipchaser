import shutil
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from test_api import client, video  # noqa: F401

from clipchaser import config, cover
from clipchaser.camera import face_detector
from clipchaser.config import Profile
from clipchaser.media import Context, MediaError
from clipchaser.worker import new_edit


def somebody():
    """A drawn head and shoulders in front of a lit wall, and where the face is."""
    image = np.full((360, 640, 3), (150, 40, 90), np.uint8)
    cv2.ellipse(image, (320, 330), (150, 110), 0, 0, 360, (25, 25, 25), -1)
    cv2.ellipse(image, (320, 170), (48, 62), 0, 0, 360, (130, 165, 215), -1)
    return image, (275, 125, 90, 90)


def test_a_portrait_has_the_face_in_its_place_and_no_wall(monkeypatch):
    image, face = somebody()
    monkeypatch.setattr(cover, "biggest_face", lambda *a: face)
    cut = cover.portrait(cv2.resize(image, (1280, 720)), detector=object())
    assert cut.shape == (cover.PORTRAIT_H, cover.W, 4)
    alpha = cut[..., 3]
    assert alpha[cover.FACE_Y, cover.FACE_X] == 255 and alpha[cover.PORTRAIT_H - 1, cover.FACE_X] == 255
    assert not alpha[60, 60] and not alpha[cover.FACE_Y, 100]  # the wall beside the head


def test_a_picture_without_a_face_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    with pytest.raises(MediaError, match="no_face"):
        cover.add_portrait(cv2.imencode(".png", np.zeros((300, 400, 3), np.uint8))[1].tobytes())
    with pytest.raises(MediaError, match="bad_image"):
        cover.add_portrait(b"nope")
    assert cover.portraits() == []


@pytest.mark.parametrize(("text", "lines"), [
    ("", []),
    ("kim astı?!", ["KİM ASTI?!"]),
    ("bu posterleri kim astı?!", ["BU POSTERLERİ", "KİM ASTI?!"]),
    ("komşusu neden\ncevap vermiyor?!", ["KOMŞUSU NEDEN", "CEVAP", "VERMİYOR?!"]),
    ("çekoslovakyalılaştıramadıklarımız", ["ÇEKOSLOVAKYALILAŞTIRAMADIKLARIMIZ"]),
])
def test_words_break_into_lines_that_stay_big(text, lines):
    assert cover.cover_lines(text, "tr") == lines
    assert cover.words_ass(text, Profile()).count("Dialogue:") == len(lines)


def test_the_scene_leaves_the_webcam_out():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    frame[:, :490] = 255
    edit = {**new_edit(0, 5), "cam": [0, 187, 490, 276], "game_x": 0}
    for high in (cover.SCENE_H, cover.H):
        view = cover.game(frame, edit, high)
        assert not view.any() and abs(view.shape[1] / view.shape[0] - cover.W / high) < 0.01


def test_a_cover_is_made_chosen_and_kept_up_to_date(client: TestClient, video):  # noqa: F811
    with video.open("rb") as f:
        stream = client.put("/api/uploads?name=yayin.mp4", content=f.read()).json()
    from test_api import wait

    clip = wait(lambda: next((c for c in client.get(f"/api/streams/{stream['id']}").json()["items"] if c["ready"]), None))
    url = f"/api/clips/{clip['id']}"

    def picture():
        return cv2.imdecode(np.frombuffer(client.get(f"{url}/cover").content, np.uint8), cv2.IMREAD_COLOR)

    first = picture()
    assert first.shape == (1920, 1080, 3)
    made = client.get(url).json()["cover_at"]
    picture()
    assert client.get(url).json()["cover_at"] == made  # not made again for nothing
    saved = client.put(f"{url}/cover", json={"text": "kim bu?!", "at": 2}).json()
    assert saved["cover"]["text"] == "kim bu?!" and saved["cover"]["at"] == 2 and saved["cover"]["kind"] is None
    assert np.abs(picture().astype(int) - first).mean() > 1
    edit = {**client.get(url).json()["edit"], "game_x": 0.9}
    client.patch(url, json={"edit": edit})
    picture()
    assert client.get(url).json()["cover_at"] > saved["cover_at"]  # the edit moved the game
    end = client.get(url).json()["src_length"]
    assert client.put(f"{url}/cover", json={"at": end}).status_code == 200
    assert client.put(f"{url}/cover", json={"at": 9999}).status_code == 422
    assert client.put(f"{url}/cover", json={"look": 9999}).status_code == 422
    assert client.put(f"{url}/cover", json={"kind": "poster"}).status_code == 422
    assert client.put(f"{url}/cover", json={"face": "../x"}).status_code == 422
    assert client.post("/api/faces", content=b"nope").status_code == 422
    assert client.get("/api/faces").json() == [] and client.get("/api/faces/aaaaaaaaaaaa").status_code == 404


def cam_clip(id="a", layout="cam", **chosen):
    cam = [0, 0, 490, 276] if layout == "cam" else None
    return {"id": id, "edit": {**new_edit(0, 4), "hook": "kim bu?!", "layout": layout, "cam": cam},
            "cover": chosen}


def test_covers_in_turn_differ_and_borrow_the_webcam_of_the_day(tmp_path, monkeypatch, video):  # noqa: F811
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(cover, "biggest_face", lambda image, *a: (200, 80, 90, 90))
    drawn = []
    real = cover.panels
    monkeypatch.setattr(cover, "panels", lambda kind, *a: drawn.append(kind) or real(kind, *a))

    def made(clip, turn=0, others=()):
        cover.make(video, tmp_path / "c.jpg", clip, Profile(), Context(), turn, others)
        return cv2.imread(str(tmp_path / "c.jpg"))

    for turn in range(3):
        assert made(cam_clip(), turn).shape == (1920, 1080, 3)
    assert drawn == list(cover.TURNS)
    game_only = cam_clip(layout="blur")
    made(game_only)
    made(game_only, others=((video, cam_clip()["edit"]),))
    made(cam_clip(face="none"))
    made(cam_clip(kind="card", y=0.0, colour="#00FF00"))
    assert drawn[3:] == ["scene", "split", "scene", "card"]


def test_the_chat_under_a_webcam_stays_out():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    assert cover.webcam(frame, {"cam": [0, 286, 560, 342]}).shape[:2] == (290, 556)


def test_a_desktop_that_replaced_the_webcam_is_not_the_streamer(monkeypatch):
    monkeypatch.setattr(cover, "biggest_face", lambda image, *a: (200, 80, 90, 90))
    rng = np.random.default_rng(1)
    room = cv2.resize(rng.integers(0, 90, (9, 16, 3), np.uint8), (486, 254))
    desktop = cv2.resize(rng.integers(0, 255, (54, 96, 3), np.uint8), (486, 254), interpolation=cv2.INTER_NEAREST)
    assert cover.best_look([desktop, room, room, room], None)[0] is room


def test_detectors_open_in_a_folder_with_turkish_letters(tmp_path, monkeypatch):
    for kind in ("frontalface_default", "smile"):
        there = tmp_path / "Kanal Şık"
        there.mkdir(exist_ok=True)
        shutil.copy(Path(cv2.data.haarcascades, f"haarcascade_{kind}.xml"), there)
    monkeypatch.setattr(cv2.data, "haarcascades", f"{there}/")
    assert not face_detector().empty() and not face_detector("smile").empty()
