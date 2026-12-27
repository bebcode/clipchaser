import numpy as np

from clipchaser.camera import cam_by_face, cam_by_size, lonely_faces, measure_cam_box, pick_cam_face, usual_frame


def test_a_still_game_face_loses_to_a_moving_one():
    frames = [[(916, 60, 80, 80), (180 + 10 * (k % 5), 870 + 3 * k, 92, 92)] + ([(500, 500, 70, 70)] if k == 4 else [])
              for k in range(9)]
    cam = pick_cam_face(frames, 9)
    assert cam and all(f[0] < 300 for f in cam)
    assert pick_cam_face([[(916, 60, 80, 80)]] * 9, 9) is None


def test_face_grids_are_menus():
    grid = [(1550 + 125 * i, 340 + 120 * j, 54, 54) for i in range(3) for j in range(3)]
    assert lonely_faces([*grid, (170, 870, 90, 90)]) == [(170, 870, 90, 90)]


def test_faint_frame_is_measured_and_noise_has_none():
    rng = np.random.default_rng(0)
    grays = []
    for _ in range(7):
        g = rng.integers(0, 255, (1080, 1920), dtype=np.uint8)
        g[790:1034, 0:434] = 30
        g[790:1034, 434:440] = g[1034:1040, 0:440] = g[784:790, 0:440] = 45
        grays.append(g)
    box = measure_cam_box(grays, (41, 815, 418, 235), (204, 875, 93, 93))
    assert all(abs(a - b) <= 3 for a, b in zip(box, (0, 790, 434, 244), strict=True))
    leaning = measure_cam_box(grays, (41, 845, 418, 235), (204, 930, 93, 93))  # the head low in the picture
    assert all(abs(a - b) <= 3 for a, b in zip(leaning, (0, 790, 434, 244), strict=True))
    noise = [rng.integers(0, 255, (1080, 1920), dtype=np.uint8) for _ in range(7)]
    assert measure_cam_box(noise, (800, 400, 418, 235), (960, 470, 93, 93)) is None


def test_known_frame_is_found_at_another_height():
    rng = np.random.default_rng(1)

    def pictures(y=None):
        out = []
        for _ in range(7):
            # the game changes a lot, but has far fewer edges than plain noise
            g = np.kron(rng.integers(0, 255, (27, 48), dtype=np.uint8), np.ones((40, 40), np.uint8))
            if y is not None:
                g[y:y + 276, 0:491] = 20
                g[y - 4:y, 0:495] = g[y + 276:y + 280, 0:495] = g[y - 4:y + 280, 491:495] = 230
            out.append(g)
        return out

    box = cam_by_size(pictures(361), [(0, 204, 491, 276)])
    assert box and abs(box[1] - 361) <= 4 and box[2:] == (491, 276)
    assert cam_by_size(pictures(), [(0, 204, 491, 276)]) is None
    assert cam_by_size(pictures(361), []) is None


def test_a_frame_two_clips_agree_on_is_found_with_one_faint_side():
    rng = np.random.default_rng(1)
    grays = []
    for _ in range(7):
        g = np.kron(rng.integers(0, 255, (27, 48), dtype=np.uint8), np.ones((40, 40), np.uint8))
        g[640:940, 0:520] = 20  # a dark game: the lower side of the webcam cannot be seen
        g[653:657, 0:495] = g[653:933, 491:495] = 230
        grays.append(g)
    known = (0, 204, 491, 276)
    assert cam_by_size(grays, [known]) is None
    assert cam_by_size(grays, [known, known]) is None  # nobody seen in it: it may be a part of the game
    assert cam_by_size(grays, [known, known], (900, 100, 400, 225)) is None
    box = cam_by_size(grays, [known, known], (20, 660, 400, 225))
    assert box and abs(box[1] - 657) <= 4


def test_the_clips_of_a_stream_agree_on_a_frame():
    assert usual_frame([(0, 286, 559, 342), (0, 187, 491, 276), (0, 640, 490, 275)]) == ((0, 187, 491, 276), 2)


def test_faces_are_found_from_a_folder_with_turkish_letters(tmp_path, monkeypatch):
    import shutil

    import cv2
    import numpy as np

    folder = tmp_path / "Şık ığ"
    shutil.copytree(cv2.data.haarcascades, folder)
    monkeypatch.setattr(cv2.data, "haarcascades", f"{folder}/")
    assert cam_by_face([np.zeros((1080, 1920), np.uint8)]) == (None, False)


def test_a_frame_in_the_corner_ends_with_the_picture():
    rng = np.random.default_rng(0)
    grays = []
    for _ in range(7):
        g = rng.integers(0, 255, (1080, 1920), dtype=np.uint8)
        g[838:1080, 1494:1920] = 30
        g[838:1080, 1488:1494] = g[832:838, 1488:1920] = 45
        grays.append(g)
    x, y, w, h = measure_cam_box(grays, (1450, 850, 340, 191), (1640, 910, 93, 93))
    assert x + w <= 1920 and y + h <= 1080 and w > 400
