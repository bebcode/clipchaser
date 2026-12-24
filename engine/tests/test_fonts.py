import re
import shutil
import subprocess
from typing import get_args

import cv2
import numpy as np
import pytest

from clipchaser import fonts
from clipchaser.captions import build_ass, captions
from clipchaser.config import CaptionStyle, HookStyle, Profile
from clipchaser.media import FFMPEG, MediaError
from clipchaser.worker import new_edit


def draw(folder, profile, edit, at, font="black"):
    """One frame of the captions on grey, and which font files libass took."""
    (folder / "fonts").mkdir(exist_ok=True)
    for id in {"black", font}:
        shutil.copy(fonts.get(id)["path"], folder / "fonts")
    (folder / "clip.ass").write_text(build_ass(edit, profile, "fill"), "utf-8")
    grey, look = f"color=0x808080:s=1080x1920:r=50:d={at + 0.1}", f"ass=clip.ass:fontsdir=fonts,trim=start={at}"
    made = subprocess.run([FFMPEG, "-nostdin", "-loglevel", "verbose", "-f", "lavfi", "-i", grey, "-vf", look,
                           "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-"], cwd=folder, capture_output=True)
    picture = cv2.imdecode(np.frombuffer(made.stdout, np.uint8), cv2.IMREAD_COLOR)
    return picture, re.findall(r"fontselect: \((.+?), .*?-> ([^,]+)", made.stderr.decode("utf-8", "replace"))


def said(text="ÇİĞ ŞÖĞÜI", **style):
    words = [{"text": w, "start": 0.5 * i, "end": 0.5 * i + 0.4} for i, w in enumerate(text.split())]
    return Profile(watermark=False, outro=False, style=CaptionStyle(**style)), {**new_edit(0, 4), "words": words}


@pytest.mark.parametrize("id", fonts.BUILTIN)
def test_the_video_is_drawn_in_the_chosen_font(tmp_path, id):
    profile, edit = said(font=id, look="plain", words=6)
    picture, chosen = draw(tmp_path, profile, edit, 0.3, id)
    file = fonts.get(id)["path"].stem.lower().replace("-", "")
    # one file for every letter: with a second one, Turkish letters would come from another font
    assert {taken.lower().replace("-", "") for _, taken in chosen} <= {file, file.removesuffix("regular")}, chosen
    assert (picture > 200).any()


@pytest.mark.parametrize("id", fonts.BUILTIN)
def test_the_widest_line_stays_inside_the_frame(tmp_path, id):
    profile, edit = said("KAHRAMANMARAŞ!", font=id, look="plain")
    picture, _ = draw(tmp_path, profile, edit, 0.2, id)
    touched = np.abs(picture.astype(int) - 128).max(2).max(0) > 20
    assert touched.any() and not touched[:4].any() and not touched[-4:].any()


@pytest.mark.parametrize("look", get_args(CaptionStyle.model_fields["look"].annotation))
@pytest.mark.parametrize("amount", [{"pace": 0.4, "strength": 0, "outline": 0}, {"pace": 3, "strength": 2, "outline": 14}])
def test_every_look_survives_the_ends_of_its_settings(tmp_path, look, amount):
    profile, edit = said("BAK NE", look=look, **amount)
    picture, _ = draw(tmp_path, profile, edit, 0.8)
    assert np.abs(picture.astype(int) - 128).max() > 60


@pytest.mark.parametrize("enter", get_args(HookStyle.model_fields["enter"].annotation))
def test_the_opening_text_arrives(tmp_path, enter):
    profile, edit = said("")
    profile.hook = HookStyle(enter=enter, font="anton", flash=False)
    first, _ = draw(tmp_path, profile, {**edit, "hook": "BAK"}, 0, "anton")
    later, _ = draw(tmp_path, profile, {**edit, "hook": "BAK"}, 0.5, "anton")
    assert np.abs(later.astype(int) - 128).max() > 60
    assert (np.abs(first.astype(int) - later).max() < 5) == (enter == "none")


def test_captions_can_come_earlier_and_stay_longer():
    profile, edit = said("bir iki", hold=1.5, shift=-0.2)
    only = captions(edit, profile)[0]
    assert [w["start"] for w in only["words"]] == [0, pytest.approx(0.3)]  # never before the clip
    assert only["end"] == pytest.approx(0.9 - 0.2 + 1.5)


@pytest.mark.parametrize("data", [b"", b"\0\1\0\0", b"\0\1\0\0\xff\xff" + bytes(50), b"OTTO" + bytes(400)])
def test_a_broken_font_is_refused(data):
    with pytest.raises(MediaError, match="bad_font"):
        fonts.read(data)


def test_a_deleted_font_becomes_the_usual_one():
    assert fonts.get("own-gone") == fonts.get("black")
