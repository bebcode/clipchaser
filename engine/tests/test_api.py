import json
import subprocess
import sys
import threading
import time

import av
import numpy as np
import pytest
from fastapi.testclient import TestClient

from clipchaser import api, config, models, moments, worker
from clipchaser.media import FFMPEG, Context, MediaError
from clipchaser.render import OPENINGS, SOUNDS, lift, video_graph
from clipchaser.sources import Vod
from clipchaser.worker import new_edit


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(worker, "transcribe", lambda path, language, ctx: [{"text": "merhaba", "start": 6, "end": 6.5}])
    monkeypatch.setattr(worker, "load", lambda: None)
    monkeypatch.setattr(worker, "has_gpu", lambda: False)
    monkeypatch.setattr(worker, "look", lambda *a: {"foreign": False, "page": False, "dark": False})  # needs a download
    monkeypatch.setattr(worker, "listen", lambda *a: [])
    app = api.create_app()
    with TestClient(app, base_url="http://localhost") as c:
        yield c
    app.state.store.close()


@pytest.fixture(scope="session")
def video(tmp_path_factory):
    """70 s of quiet tone with a loud part at 40 s."""
    path = tmp_path_factory.mktemp("video") / "yayin.mp4"
    subprocess.run([FFMPEG, "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=70", "-f", "lavfi", "-i",
                    "aevalsrc='(0.02+0.6*between(t,40,46))*sin(2*PI*300*t)':d=70", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return path


def wait(check, seconds=40):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if value := check():
            return value
        time.sleep(0.1)
    raise AssertionError("timed out")


def test_with_a_graphics_card_captions_are_there_before_a_decision(client, video, monkeypatch):
    monkeypatch.setattr(worker, "has_gpu", lambda: True)
    stream = client.put("/api/uploads?name=yayin.mp4", content=video.read_bytes()).json()

    def captioned():
        items = client.get(f"/api/streams/{stream['id']}").json()["items"]
        return items and all(c["transcribed"] for c in items) and items

    clip = wait(captioned)[0]
    assert clip["state"] == "new" and clip["edit"]["words"]
    assert clip["revision"] == 0  # still untouched: a webcam found later may be used


def test_a_file_becomes_a_finished_clip(client, video):
    stream = client.put("/api/uploads?name=yayin.mp4", content=video.read_bytes()).json()
    assert stream["title"] == "yayin" and "file" not in stream

    def ready():
        items = client.get(f"/api/streams/{stream['id']}").json()["items"]
        return items and all(c["ready"] for c in items) and items

    clip = wait(ready)[0]
    assert clip["start"] < 40 < clip["end"]
    edit = {**clip["edit"], "start": 5, "end": 9, "hook": "BAK\nŞİMDİ", "layout": "fill"}
    assert client.patch(f"/api/clips/{clip['id']}", json={"state": "kept", "title": "a/b:c"}).status_code == 200
    wait(lambda: client.get(f"/api/clips/{clip['id']}").json()["transcribed"])
    words = client.get(f"/api/clips/{clip['id']}").json()["edit"]["words"]
    assert client.patch(f"/api/clips/{clip['id']}", json={"edit": {**edit, "words": words}}).json()["captions"][0]["words"]
    assert client.post(f"/api/clips/{clip['id']}/render").status_code == 202
    done = wait(lambda: client.get(f"/api/clips/{clip['id']}").json()["output"])
    assert done["duration"] == pytest.approx(4, abs=0.15)  # the end card adds nothing
    other = client.post(f"/api/clips/{clip['id']}/copy").json()
    assert other["id"] != clip["id"] and other["output"] is None and other["edit"]["words"][0]["text"] == "merhaba"
    assert client.put("/api/profile/sound", content=b"not a sound").status_code == 422
    sound = client.get("/api/sounds/boom").content
    assert client.put("/api/profile/sound", content=sound).json()["own_sound"]
    shorter = {**other["edit"], "censor": False, "light": 0.6, "hide": [[0, 0, 64, 36], [1000, 500, 920, 580]],
               "hook_style": {"sound": "own", "look": "outline"},
               "cuts": [[6, 7]],
               "words": [{**other["edit"]["words"][0], "censor": True}]}
    assert client.patch(f"/api/clips/{other['id']}", json={"edit": shorter}).json()["censored"] == []
    assert client.post(f"/api/clips/{other['id']}/render").status_code == 202
    done = wait(lambda: client.get(f"/api/clips/{other['id']}").json()["output"])
    assert done["duration"] == pytest.approx(3, abs=0.15)
    with av.open(next((config.DATA / "streams").glob(f"*/{other['id']}/clip.mp4"))) as made:  # no holes in the sound
        assert sum(f.samples for f in made.decode(audio=0)) / 48000 == pytest.approx(3, abs=0.05)
    file = client.get(f"/api/clips/{clip['id']}/output?download=1")
    assert file.status_code == 200 and "a%20b%20c.mp4" in file.headers["content-disposition"]
    assert client.get(f"/api/clips/{clip['id']}/video", headers={"Range": "bytes=0-9"}).status_code == 206
    assert client.delete(f"/api/streams/{stream['id']}").status_code == 204
    assert not (config.DATA / "streams" / stream["id"]).exists()


def test_what_is_hidden_cannot_be_read_and_the_rest_stays():
    # fine stripes, like small letters: hidden they become one even grey
    stripes = "color=black:s=1920x1080:d=0.1,format=yuv420p,geq=lum='255*mod(floor(X/8),2)':cb=128:cr=128[src]"

    def spread(hide):
        graph = f"{stripes};{video_graph('fill', None, 0.5, hide)}"
        made = subprocess.run([FFMPEG, "-loglevel", "error", "-filter_complex", graph, "-map", "[pic]", "-frames:v", "1",
                               "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True, check=True)
        picture = np.frombuffer(made.stdout, np.uint8).reshape(1920, 1080)
        return picture[700:900, 300:700].std(), picture[1500:1700, 300:700].std()

    assert min(spread([])) > 80
    inside, below = spread([[701, 351, 517, 203]])  # odd numbers, as a mouse makes them
    assert inside < 6 and below > 80


def test_light_lifts_the_shadows_and_keeps_black_and_white():
    def through(grey):
        colour = f"color=0x{grey:02x}{grey:02x}{grey:02x}:s=16x16"
        made = subprocess.run([FFMPEG, "-loglevel", "error", "-f", "lavfi", "-i", colour,
                               "-vf", f"{lift(0.6)}format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True)
        return made.stdout[0]

    assert through(0) <= 2 and through(255) >= 253
    assert through(26) == pytest.approx(60, abs=4)  # 26 -> 40 -> 60


def test_other_sites_cannot_use_the_api(client):
    assert client.get("/api/streams", headers={"Host": "evil.com"}).status_code == 403
    assert client.post("/api/streams", json={"url": "x"}, headers={"Origin": "https://evil.com"}).status_code == 403
    assert client.post("/api/streams", json={"url": "x"}, headers={"Origin": "http://localhost:4747"}).status_code == 422


def test_broken_upload_leaves_nothing_behind(client):
    assert client.put("/api/uploads?name=x.mp4", content=b"not a video").status_code == 422
    assert client.put("/api/uploads?name=x.exe", content=b"x").status_code == 422
    assert client.get("/api/streams").json() == [] and not any((config.DATA / "streams").glob("*"))


def test_edit_limits(client):
    store = client.app.state.store
    clip = store.add("clips", {"stream_id": "s", "ready": True, "src_length": 60, "revision": 0, "title": "", "start": 0,
                               "transcribed": True, "state": "new", "edit": worker.new_edit(0, 30), "output": None})
    url, edit = f"/api/clips/{clip['id']}", clip["edit"]
    assert client.patch(url, json={"edit": {**edit, "end": 90}}).status_code == 422
    assert client.patch(url, json={"edit": {**edit, "end": 1}}).status_code == 422
    assert client.patch(url, json={"edit": {**edit, "cam": [1900, 0, 100, 100]}}).status_code == 422
    assert client.patch(url, json={"edit": edit}).json()["revision"] == 0
    for start, end in ((0.1, 3.1), (16.1, 19.1)):  # 3 seconds, but not in binary
        assert client.patch(url, json={"edit": {**edit, "start": start, "end": end}}).status_code == 200
        assert client.patch(url, json={"edit": {**edit, "end": end + 1, "cuts": [[start, start + end - 2]]}}).status_code == 200
    past = client.patch(url, json={"edit": {**edit, "cam": [1500, 860, 422, 223]}}).json()  # as an older version measured it
    assert past["edit"]["cam"] == [1500, 860, 420, 220]
    assert client.patch(url, json={"edit": {**edit, "hook": "x"}}).json()["revision"] == past["revision"] + 1
    assert client.patch(url, json={"edit": {**edit, "cuts": [[0, 28]]}}).status_code == 422
    assert client.patch(url, json={"edit": {**edit, "style": {"look": "x"}}}).status_code == 422


def test_unfinished_tasks_continue_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    ran = []
    monkeypatch.setattr(worker.Worker, "_scan", lambda self, task, ctx: ran.append(task["id"]))
    first = api.create_app(start_worker=False)
    task = first.state.store.add("tasks", {"kind": "scan", "stream_id": "s", "clip_id": None, "state": "running", "progress": 0.4,
                                           "message": "", "error": ""})
    first.state.store.close()
    second = api.create_app()
    with TestClient(second, base_url="http://localhost"):
        wait(lambda: second.state.store.get("tasks", task["id"])["state"] == "done", 5)
    second.state.store.close()
    assert ran == [task["id"]]


def test_first_run_follows_the_browser_language(client):
    assert client.get("/api/profile", headers={"Accept-Language": "ja,en"}).json()["language"] == "en"
    assert client.get("/api/profile", headers={"Accept-Language": "tr-TR"}).json()["language"] == "en"  # already decided


def test_rendering_all_kept_clips_skips_the_finished_ones(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    app = api.create_app(start_worker=False)
    store = app.state.store
    stream = store.add("streams", {"url": "x"})
    clip = {"stream_id": stream["id"], "ready": True, "revision": 2, "start": 0, "state": "kept", "output": None}
    wanted = [store.add("clips", clip)["id"], store.add("clips", {**clip, "start": 5, "output": {"revision": 1}})["id"]]
    store.add("clips", {**clip, "output": {"revision": 2}})
    store.add("clips", {**clip, "state": "new"})
    with TestClient(app, base_url="http://localhost") as c:
        url = f"/api/streams/{stream['id']}/render"
        assert [t["clip_id"] for t in c.post(url).json()] == wanted
        assert c.post(url).json() == []
    store.close()


def test_profile_and_avatar(client):
    import cv2
    import numpy as np

    profile = client.get("/api/profile").json()
    assert client.put("/api/profile", json={**profile, "name": "Kanal"}).json()["name"] == "Kanal"
    assert client.put("/api/profile", json={**profile, "accent": "red"}).status_code == 422
    assert client.put("/api/profile/avatar", content=b"nope").status_code == 422
    png = cv2.imencode(".png", np.zeros((40, 60, 3), np.uint8))[1].tobytes()
    assert client.put("/api/profile/avatar", content=png).json()["avatar"]


@pytest.mark.parametrize("drops", [1, 3])
def test_a_lost_connection_is_tried_again(tmp_path, monkeypatch, drops):
    monkeypatch.setattr(config, "DATA", tmp_path)
    app = api.create_app(start_worker=False)
    store, w, tries = app.state.store, app.state.worker, []

    def download(args, ctx, *rest, **options):
        if "-t" in args:
            tries.append(args)
            args[-1].write_bytes(b"half")
            if len(tries) <= drops:
                raise MediaError("Connection timed out")
            args[-1].write_bytes(b"video")

    monkeypatch.setattr(worker, "ffmpeg", download)
    monkeypatch.setattr(worker, "duration_of", lambda path: 70)
    monkeypatch.setattr(worker, "from_zero", lambda path, ctx: 0)
    monkeypatch.setattr(worker, "find_cam", lambda *a: ((0, 0, 100, 100), False, False))
    monkeypatch.setattr(worker.Worker, "_vod", lambda self, stream: Vod("kick", "", "", "", "", 0, 5000, "https://x/a.m3u8"))
    stream = store.add("streams", {"platform": "kick", "url": "x", "duration": 5000})
    clip = w.add_clip(stream, 1000, 1040, 1.0, [])
    ctx = Context()
    monkeypatch.setattr(ctx.stop, "wait", lambda seconds: False)
    task = {"clip_id": clip["id"], "stream_id": stream["id"]}
    if drops == 3:
        with pytest.raises(MediaError, match="^connection$"):
            w._fetch(task, ctx)
    else:
        w._fetch(task, ctx)
    assert not list(tmp_path.rglob("*.part.mp4"))
    assert len(tries) == min(drops + 1, 3) and store.get("clips", clip["id"])["ready"] == (drops == 1)
    store.close()


def test_a_wrong_webcam_frame_is_put_right_by_the_other_clips(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    app = api.create_app(start_worker=False)
    store, w = app.state.store, app.state.worker
    monkeypatch.setattr(worker, "sample", lambda *a: [])
    monkeypatch.setattr(worker, "cam_by_size", lambda grays, known, face: (0, 187, *known[0][2:]))
    stream = store.add("streams", {"platform": "kick", "url": "x", "duration": 5000})

    def measured(cam, **more):
        clip = w.add_clip(stream, 1000, 1040, 1.0, [])
        store.update("clips", clip["id"], ready=True, cam=cam, **{"framed": cam is not None, "measured": True, **more})
        if cam:
            w._agree_on_frame(stream["id"], clip["id"], cam)
        return clip["id"]

    wrong, edited = measured((0, 286, 559, 342)), measured((0, 286, 540, 330), revision=1)
    none, elsewhere = measured(None), measured((1400, 700, 300, 170))
    right = (0, 187, 491, 276)
    measured(right)
    copied = measured(right, measured=False)  # looked for with the size of the one before: no vote of its own
    assert tuple(store.get("clips", wrong)["cam"]) == (0, 286, 559, 342)  # one against one
    store.update("clips", copied, framed=False, revision=1)
    measured(right)
    late = measured((0, 200, 600, 350))
    cams = {id: tuple(store.get("clips", id)["cam"]) for id in (wrong, edited, none, elsewhere, late)}
    assert cams == {wrong: right, none: right, late: right, edited: (0, 286, 540, 330), elsewhere: (1400, 700, 300, 170)}
    assert store.get("clips", elsewhere)["framed"]
    measured(right, measured=False)  # three agree, two of them on their own: people in the game are no webcam
    assert not store.get("clips", elsewhere)["framed"] and store.get("clips", elsewhere)["edit"]["layout"] == "blur"
    store.close()


def test_the_old_sound_switch_still_counts():
    assert config.Profile.model_validate({"hook_sound": False}).hook.sound == "none"
    assert config.Profile.model_validate({"hook_sound": True}).hook.sound == "whoosh"


@pytest.mark.parametrize(("before", "now"), [("ping", "notify"), ("hit", "boom"), ("scratch", "whoosh"), ("own", "own")])
def test_a_replaced_sound_becomes_a_recorded_one(before, now):
    assert config.Profile.model_validate({"hook": {"sound": before}}).hook.sound == now


def test_every_sound_can_be_heard_and_is_credited(client):
    credits = (SOUNDS / "CREDITS.md").read_text("utf-8")
    for name in (*OPENINGS, "click", "bell"):
        with av.open(str(SOUNDS / f"{name}.flac")) as file:
            sound = np.concatenate([f.to_ndarray().ravel() for f in file.decode(audio=0)]) / 32768
        assert 0.1 < abs(sound).max() <= 0.95 and f"| {name} |" in credits
        # openings hit at once and are over soon; half a second of build-up made every clip feel slow
        assert len(sound) < 48000 * 2 and abs(sound).argmax() < 48000 * 2 * 0.2
    assert all(client.get(f"/api/sounds/{name}").status_code == 200 for name in OPENINGS)
    assert client.get("/api/sounds/own").status_code == client.get("/api/sounds/..%2Fclick").status_code == 404


def test_a_font_is_added_used_and_removed(client):
    assert client.post("/api/fonts", content=b"no font").json()["detail"] == "bad_font"
    data = (config.ASSETS / "Anton-Regular.ttf").read_bytes()
    id = client.post("/api/fonts", content=data).json()["id"]
    assert client.post("/api/fonts", content=data).json()["id"] == id  # the same file once
    assert [f["id"] for f in client.get("/api/fonts").json() if f["own"]] == [id]
    assert client.get(f"/api/fonts/{id}").content == data
    assert client.delete("/api/fonts/black").status_code == 204  # ClipChaser's own ones stay
    assert client.delete(f"/api/fonts/{id}").status_code == 204
    assert client.get(f"/api/fonts/{id}").status_code == 404 and client.get("/api/fonts/black").status_code == 200


def test_a_speech_model_is_downloaded_stopped_and_deleted(client, tmp_path, monkeypatch):
    monkeypatch.setattr(models, "folder", lambda id: tmp_path / "hub" / id)
    waits, real = [sys.executable, "-c", "import time; time.sleep(60)"], subprocess.Popen
    monkeypatch.setattr(models.subprocess, "Popen", lambda command, **how: real(waits, **how))

    def state(id):
        return next(m for m in client.get("/api/models").json() if m["id"] == id)

    assert client.post("/api/models/other").status_code == 404
    assert client.post("/api/models/small").status_code == 202
    blob = tmp_path / "hub/small/blobs/x.incomplete"
    blob.parent.mkdir(parents=True)
    blob.write_bytes(bytes(4_860_000))
    assert state("small")["progress"] == pytest.approx(0.01) and not state("small")["here"]
    assert client.delete("/api/models/small").status_code == 204  # stops, and keeps what came
    assert state("small")["progress"] is None and blob.exists() and not state("small")["failed"]
    waits[2] = "raise SystemExit(1)"
    client.post("/api/models/small")
    wait(lambda: state("small")["failed"])
    for id in ("small", "large-v3-turbo"):
        file = tmp_path / "hub" / id / "snapshots/1/model.bin"
        file.parent.mkdir(parents=True)
        file.touch()
        assert state(id)["here"]
    assert client.delete("/api/models/small").status_code == 204 and not state("small")["here"]
    assert client.delete("/api/models/large-v3-turbo").json()["detail"] == "model_in_use"


@pytest.mark.parametrize("wrong", [{"font": "../x"}, {"pace": 9}, {"outline": -1}, {"shift": 2}, {"outline_colour": "red"}])
def test_a_style_out_of_range_is_refused(client, wrong):
    assert client.put("/api/profile", json={"style": wrong}).status_code == 422


def test_the_dictionary_grows_one_line_at_a_time_and_corrects_old_clips(client):
    store = client.app.state.store
    word = {"start": 1, "end": 2, "text": "otoborga"}
    ids = [store.add("clips", {"stream_id": "s", "edit": {**new_edit(0, 9), "words": [{**word, "text": t}]}, "revision": 0})["id"]
           for t in ("Otoborga,", "başka")]
    client.post("/api/profile/dictionary", json={"heard": "otoborga", "write": "otopark"})
    saved = client.post("/api/profile/dictionary", json={"heard": "Otoborga", "write": "otoparka"}).json()["dictionary"]
    assert saved == [{"heard": "Otoborga", "write": "otoparka"}]  # the same mistake once, the newest answer wins
    assert client.post("/api/profile/dictionary/apply").json() == {"changed": 1}
    assert client.post("/api/profile/dictionary/apply").json() == {"changed": 0}
    assert [store.get("clips", id)["edit"]["words"][0]["text"] for id in ids] == ["otoparka,", "başka"]
    assert store.get("clips", ids[0])["revision"] == 1
    assert client.post("/api/profile/dictionary", json={"write": "  "}).status_code == 422


def test_a_reason_goes_away_with_the_rejection(client):
    store = client.app.state.store
    clip = {"stream_id": "s", "edit": new_edit(0, 9), "revision": 0, "ready": False, "transcribed": False}
    id = store.add("clips", clip)["id"]
    assert client.patch(f"/api/clips/{id}", json={"state": "rejected", "reason": "rights"}).json()["reason"] == "rights"
    assert client.patch(f"/api/clips/{id}", json={"title": "x"}).json()["reason"] == "rights"
    assert client.patch(f"/api/clips/{id}", json={"state": "new"}).json()["reason"] is None


def test_looks_are_saved_under_a_name(client):
    profile = client.get("/api/profile").json()
    preset = {"name": "Sarı", "style": profile["style"], "hook": profile["hook"]}
    assert client.put("/api/profile", json={**profile, "presets": [preset]}).json()["presets"] == [preset]
    assert client.put("/api/profile", json={**profile, "presets": [{**preset, "name": ""}]}).status_code == 422


def test_clips_are_there_while_chat_is_still_being_read(client, monkeypatch):
    """What was shown early stays, a clip added by hand meanwhile is not found again, and the end result is not poorer."""
    length, go = 4 * 3600, threading.Event()
    spikes = (2000, 5000, 8000, 13000)
    chat = [(at + i / 10, f"s{i}", "KEKW") for at in spikes for i in range(60)]

    def page(vod, offset, ctx):
        if offset > 10800:
            go.wait(20)
        return [m for m in chat if offset <= m[0] < offset + 15], offset, offset + 15

    vod = Vod("twitch", "https://www.twitch.tv/videos/1", "yayın", "kanal", "1", 0, length, "")
    monkeypatch.setattr(worker.sources, "resolve", lambda url: vod)
    monkeypatch.setitem(moments.PAGES, "twitch", page)
    monkeypatch.setattr(worker.Worker, "_fetch", lambda *a: None)
    client.put("/api/profile", json={"clip_count": 4, "listen": False})
    id = client.post("/api/streams", json={"url": vod.url}).json()["id"]

    def items():
        return client.get(f"/api/streams/{id}").json()["items"]

    def around(clips):
        return [at for at in spikes for c in clips if c["start"] < at < c["end"]]

    shown = wait(lambda: len(items()) >= 2 and items())
    assert set(around(shown)) < set(spikes) and client.get(f"/api/streams/{id}").json()["scan"]["state"] == "running"
    assert client.post(f"/api/streams/{id}/clips", json={"start": 12980, "end": 13020}).status_code == 201
    go.set()
    wait(lambda: client.get(f"/api/streams/{id}").json()["scan"]["state"] == "done")
    assert {c["id"] for c in shown} < {c["id"] for c in items()}
    assert around(items()) == list(spikes)


@pytest.mark.parametrize("laughs, found", [([(2500, 0.7)], [(2470, 2515)]), ([], []), (None, None)])
def test_with_few_people_in_chat_the_laughs_of_the_stream_decide(client, monkeypatch, laughs, found):
    chat = [(at + i, f"s{i}", "KEKW") for at in (2000, 5000) for i in range(4)]
    vod = Vod("twitch", "https://www.twitch.tv/videos/1", "yayın", "kanal", "1", 0, 7200, "")
    monkeypatch.setattr(worker.sources, "resolve", lambda url: vod)
    monkeypatch.setitem(moments.PAGES, "twitch",
                        lambda vod, at, ctx: ([m for m in chat if at <= m[0] < at + 15], at, at + 15))
    monkeypatch.setattr(worker.Worker, "_fetch", lambda *a: None)
    monkeypatch.setattr(worker.voice, "laughing", lambda *a: laughs)
    monkeypatch.setattr(worker, "load", lambda: None)
    client.put("/api/profile", json={"clip_count": 4, "listen": False})
    id = client.post("/api/streams", json={"url": vod.url}).json()["id"]
    wait(lambda: client.get(f"/api/streams/{id}").json()["scan"]["state"] == "done")
    items = client.get(f"/api/streams/{id}").json()["items"]
    if found is None:  # no sound or no model: chat has to do, as before
        assert [c["start"] < 2000 < c["end"] or c["start"] < 5000 < c["end"] for c in items] == [True, True]
    else:
        assert [(c["start"], c["end"]) for c in items] == found and all(c["heard"] for c in items)


def test_the_description_can_be_empty_or_left_to_the_panel(client):
    clip = client.app.state.worker.add_clip({"id": "s"}, 0, 40, None, [])
    url = f"/api/clips/{clip['id']}"
    assert client.patch(url, json={"description": ""}).json()["description"] == ""
    assert client.patch(url, json={"title": "ad"}).json()["description"] == ""  # untouched
    assert client.patch(url, json={"description": None}).json()["description"] is None
    assert client.patch(url, json={"description": "x" * 5001}).status_code == 422


def test_the_sample_needs_no_model_and_no_network(client, monkeypatch):
    def never(*a):
        raise AssertionError("the sample must work right after the installation")

    for name in ("transcribe", "listen", "load"):
        monkeypatch.setattr(worker, name, never)
    monkeypatch.setattr(worker.sources, "resolve", never)
    stream = client.post("/api/sample").json()
    assert client.post("/api/sample").json()["id"] == stream["id"]

    def finished():
        now = client.get(f"/api/streams/{stream['id']}").json()
        assert not [t for t in now["tasks"] if t["state"] == "failed"]
        return now["scan"]["state"] == "done" and all(c["transcribed"] for c in now["items"]) and now["items"]

    clips = wait(finished)
    assert len(clips) >= 2 and all(c["edit"]["words"] and c["laughter"] and c["edit"]["layout"] == "cam" for c in clips)
    first = client.get(f"/api/clips/{clips[0]['id']}").json()
    assert first["censored"]
    assert client.delete(f"/api/streams/{stream['id']}").status_code == 204
    assert (config.ASSETS / "sample" / "video.mp4").exists()


def test_nobody_can_be_recognised_in_the_sample_chat():
    messages = moments.ChatLog(config.ASSETS / "sample" / "chat.jsonl").messages()
    assert messages and all(user.isdigit() for _, user, _ in messages)
    kept = {word for _, _, text in messages for word in moments.EMOTE.sub("", text).split()}
    assert kept <= {".", "KEKW", "OHA", "OYY"}


def test_making_room_deletes_only_rejected_videos_and_they_can_come_back(client, video):
    stream = client.put("/api/uploads?name=yayin.mp4", content=video.read_bytes()).json()
    client.post(f"/api/streams/{stream['id']}/clips", json={"start": 5, "end": 15})

    def clips():
        items = client.get(f"/api/streams/{stream['id']}").json()["items"]
        return len(items) > 1 and all(c["ready"] for c in items) and items

    kept, gone, *_ = (c["id"] for c in wait(clips))
    client.patch(f"/api/clips/{kept}", json={"state": "kept"})
    copy = client.post(f"/api/clips/{gone}/copy").json()["id"]  # shares its footage with the rejected one
    assert client.get("/api/storage").json()["rejected"] == 0
    client.patch(f"/api/clips/{gone}", json={"state": "rejected", "reason": "dull"})
    before = client.get("/api/storage").json()
    assert before["streams"][0]["size"] > video.stat().st_size
    assert client.delete("/api/storage/rejected").status_code == 204
    assert client.get(f"/api/clips/{gone}/video").status_code == 404
    assert client.get(f"/api/clips/{kept}/video").status_code == client.get(f"/api/clips/{copy}/video").status_code == 200
    left = client.get(f"/api/clips/{gone}").json()
    assert left["emptied"] and left["state"] == "rejected" and left["reason"] == "dull"
    assert client.get("/api/storage").json()["rejected"] == 0
    client.post(f"/api/clips/{gone}/fetch")
    wait(lambda: client.get(f"/api/clips/{gone}").json()["ready"])
    assert client.get(f"/api/clips/{gone}/video").status_code == 200


@pytest.mark.parametrize("heard, state", [("merhaba", "kept"), ("merhaba siktir git buradan", "new")])
def test_a_flawless_clip_is_prepared_without_asking(tmp_path, monkeypatch, heard, state):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(worker, "look", lambda *a: {"foreign": False, "page": False, "dark": False})
    config.save_profile(config.Profile(auto=True))
    app = api.create_app(start_worker=False)
    store, work = app.state.store, app.state.worker
    monkeypatch.setattr(work, "enqueue", lambda kind, stream, clip=None: asked.append((kind, clip)))
    asked = []
    stream = store.add("streams", {"platform": "kick", "channel": "a", "started": 1})["id"]
    said = [{"text": w, "start": 6 + i, "end": 6.5 + i} for i, w in enumerate(heard.split())]
    (work.folder(stream) / "speech.jsonl").write_text(json.dumps(["tr", 0, said]), "utf-8")
    clip = store.add("clips", {"stream_id": stream, "start": 0, "src_start": 0, "src_length": 60, "score": 3, "laughter": 0.5,
                               "ready": True, "transcribed": True, "state": "new", "cam": None, "framed": False, "revision": 0,
                               "output": None, "edit": {**new_edit(0, 30), "words": said[:1]}})["id"]
    work._check_new(stream)
    assert asked == [("check", clip)]
    work._check({"clip_id": clip, "stream_id": stream}, Context())
    now = store.get("clips", clip)
    assert now["state"] == state and bool(now.get("auto")) == (state == "kept") == (("render", clip) in asked)
    work._check_new(stream)
    assert asked.count(("check", clip)) == 1  # known already
    with TestClient(app, base_url="http://localhost") as client:
        [item] = client.get(f"/api/streams/{stream}").json()["items"]
        assert "second" not in item and ("swear" in str(item["problems"])) == (state == "new")
        if state == "new":  # cut it out, and it is fine
            edit = {**item["edit"], "end": 6.9}
            assert client.patch(f"/api/clips/{clip}", json={"edit": edit}).json()["problems"] == []
        assert client.patch(f"/api/clips/{clip}", json={"state": "kept"}).json()["auto"] is False
    store.close()


def test_a_stream_without_a_webcam_borrows_the_face_of_another_day(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    app = api.create_app(start_worker=False)
    store, work = app.state.store, app.state.worker
    today, old, new, other = (store.add("streams", {"platform": "kick", "channel": c, "started": s})["id"]
                              for c, s in (("a", 9), ("a", 1), ("a", 5), ("b", 7)))
    clips = {}
    def add(stream, cam=(0, 0, 320, 180)):
        clip = store.add("clips", {"stream_id": stream, "ready": True, "framed": True, "cam": cam, "edit": {"cam": cam}})
        src = work.folder(stream, clip["id"]) / "src.mp4"
        src.touch()
        clips.setdefault(stream, []).append(src)

    for stream in (old, new, other, old, new, other):
        add(stream)
    add(new, (900, 300, 190, 103))  # a window in the game
    add(today, (900, 300, 190, 103))
    assert not work._with_webcam(store.list("clips", today))
    assert {src for src, _ in work._faces_of_other_days(today)} == set(clips[new][:2])
    assert [src for src, _ in work._faces_of_other_days(other)] == []
    store.close()
