"""Paths and the streamer profile."""

import ctypes
import json
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Literal, get_args

from platformdirs import user_data_path
from pydantic import BaseModel, Field, ValidationError, model_validator


def _package() -> str:
    """The name of the package from the Microsoft Store that we run in, or nothing. Its files cannot be changed."""
    if sys.platform != "win32":
        return ""
    size, name = ctypes.c_uint32(256), ctypes.create_unicode_buffer(256)
    return "" if ctypes.WinDLL("kernel32").GetCurrentPackageFamilyName(ctypes.byref(size), name) else name.value


def _usual() -> Path:
    """Windows moves what a package writes to AppData into a folder of the package. By its real name others find it too."""
    if STORE:
        return user_data_path() / "Packages" / STORE / "LocalCache" / "Local" / "clipchaser"
    return user_data_path("clipchaser", appauthor=False)


STORE = _package()
LOCATION = "location.txt"
FIXED = bool(os.environ.get("CLIPCHASER_DATA"))  # whoever set this decides, not the panel
BASE = Path(os.environ.get("CLIPCHASER_DATA") or _usual())


def _chosen() -> Path:
    """The folder that the streamer moved everything to (place.py)."""
    try:
        return Path((BASE / LOCATION).read_text("utf-8-sig").splitlines()[0])
    except (OSError, ValueError, IndexError):
        return BASE


DATA = BASE if FIXED else _chosen()
# Hugging Face only hands out the speech models: no usage statistics, and not the account someone is signed in with
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
if STORE:  # so that they are gone with the package
    os.environ.setdefault("HF_HUB_CACHE", str(_usual() / "models"))
ASSETS = Path(__file__).parent / "assets"
WEB = Path(__file__).parent / "web"


LOCK = threading.RLock()  # the profile is read and written by several requests and tasks at once
COLOUR = r"^#[0-9a-fA-F]{6}$"
FONT_ID = r"^[a-z0-9-]{1,40}$"  # fonts.py; an unknown one is drawn in the usual font
# sounds that are gone, and the one that took their place
SOUND_BEFORE = {"ping": "notify", "hit": "boom", "drum": "boom", "gong": "boom", "scratch": "whoosh", "camera": "pop"}


class CaptionStyle(BaseModel):
    """How the spoken words look. A clip without its own style follows the profile's."""

    look: Literal["pop", "line", "box", "panel", "plain", "soft", "slam", "fill", "type", "neon"] = "pop"
    font: str = Field("black", pattern=FONT_ID)
    size: float = Field(1, ge=0.5, le=1.4)
    words: int = Field(3, ge=1, le=6)  # on screen together
    y: int | None = Field(None, ge=200, le=1750)  # None: the best place for the layout
    colour: str | None = Field(None, pattern=COLOUR)  # of the word being spoken; None: the accent
    text: str = Field("#FFFFFF", pattern=COLOUR)
    capitals: bool = True
    outline: int = Field(6, ge=0, le=14)
    outline_colour: str = Field("#000000", pattern=COLOUR)
    pace: float = Field(1, ge=0.4, le=3)  # how long the movements take
    strength: float = Field(1, ge=0, le=2)  # how far they go
    hold: float = Field(0.6, ge=0, le=2)  # seconds a line stays after its last word
    shift: float = Field(0, ge=-0.5, le=0.5)  # seconds the captions come later, or earlier when negative


class HookStyle(BaseModel):
    """The opening text and its sound. A clip without its own follows the profile's."""

    look: Literal["box", "outline"] = "box"
    size: float = Field(1, ge=0.5, le=1.3)
    y: int | None = Field(None, ge=200, le=1750)  # None: the best place for the layout
    seconds: float = Field(1.8, ge=1, le=6)
    colour: str | None = Field(None, pattern=COLOUR)  # of the box, or of the outlined letters; None: the accent
    font: str = Field("black", pattern=FONT_ID)
    enter: Literal["pop", "slide", "fade", "none"] = "pop"
    pace: float = Field(1, ge=0.4, le=3)
    flash: bool = True  # a short white flash as the clip opens
    sound: Literal["none", "whoosh", "slam", "boom", "pop", "notify", "own"] = "whoosh"
    volume: float = Field(1, ge=0.1, le=1.5)

    @model_validator(mode="before")
    @classmethod
    def from_older_versions(cls, data):
        if isinstance(data, dict) and data.get("sound") in SOUND_BEFORE:
            return {**data, "sound": SOUND_BEFORE[data["sound"]]}
        return data


class Preset(BaseModel):
    """A look the streamer saved under a name."""

    name: str = Field(min_length=1, max_length=24)
    style: CaptionStyle
    hook: HookStyle


class Fix(BaseModel):
    """One line of the dictionary: how a word is written, and what Whisper hears instead of it."""

    write: str = Field(min_length=1, max_length=60, pattern=r"\S")
    heard: str = Field("", max_length=60)  # empty: a name, small mistakes in it are recognised


class Profile(BaseModel):
    """Everything that makes a clip belong to one streamer."""

    name: str = Field("", max_length=40)
    handle: str = Field("", max_length=40)
    accent: str = Field("#FFD33D", pattern=COLOUR)
    style: CaptionStyle = Field(default_factory=CaptionStyle)
    language: Literal["tr", "en", "de", "es", "fr", "pt", "ar", "ru"] = "tr"
    watermark: bool = True
    outro: bool = True
    outro_text: str = Field("Her gün yeni klip", max_length=32)
    hook: HookStyle = Field(default_factory=HookStyle)
    share_text: str = Field("", max_length=1000)  # ends every description: links, hashtags
    censor: bool = True
    censor_words: list[str] = Field(default_factory=list, max_length=200)  # added to the built-in list
    censor_allowed: list[str] = Field(default_factory=list, max_length=200)  # taken out of the built-in list
    model: Literal["small", "medium", "large-v3-turbo", "large-v3"] = "large-v3-turbo"  # hears the speech
    presets: list[Preset] = Field(default_factory=list, max_length=20)
    dictionary: list[Fix] = Field(default_factory=list, max_length=300)
    startup_asked: bool = False  # whether to open with the computer; the answer itself is in Windows (startup.py)
    listen: bool = True  # also look for moments in what is said; needs a graphics card
    auto_update: bool = True  # fetch new versions by itself, and install them when ClipChaser is closed (updates.py)
    auto: bool = False  # clips in which the check finds nothing are prepared without asking
    clip_count: int | None = Field(None, ge=1, le=20)  # None: by the length of the stream
    agreed: bool = False  # to use only their own streams, or ones they have permission for
    notify: Literal["", "tr", "en"] = ""  # the language of the notifications; empty: they did not ask for any

    @model_validator(mode="before")
    @classmethod
    def from_older_versions(cls, data):
        if isinstance(data, dict) and data.get("hook_sound") is False and "hook" not in data:
            return {**data, "hook": {"sound": "none"}}
        return data


def sound_path() -> Path:
    """The streamer's own opening sound."""
    return DATA / "opening.wav"


def avatar_path() -> Path:
    return DATA / "avatar.png"


def first_run(accept_language: str | None) -> None:
    """Until the streamer saves a profile, assume they speak what their browser speaks."""
    with LOCK:
        if not accept_language or (DATA / "profile.json").exists():
            return
        language = accept_language[:2].lower()
        known = language in get_args(Profile.model_fields["language"].annotation)
        save_profile(Profile() if language == "tr" else Profile(language=language if known else "en", outro_text=""))


def load_profile() -> Profile:
    with LOCK:
        path = DATA / "profile.json"
        if not path.exists():
            return Profile()
        try:
            data = json.loads(path.read_text("utf-8"))
            return Profile.model_validate(data)
        except ValidationError as e:  # from a newer version, or edited by hand: only what cannot be read is left out
            bad = {error["loc"][0] for error in e.errors() if error["loc"]}
            data = {k: v for k, v in data.items() if k not in bad} if isinstance(data, dict) else {}
        except ValueError:  # cut off, for example when the power went
            data = {}
        path.replace(path.with_suffix(".broken.json"))
        logging.getLogger("clipchaser").warning("some settings could not be read; the old file is profile.broken.json")
        profile = Profile.model_validate(data)
        save_profile(profile)
        return profile


def save_profile(profile: Profile) -> None:
    with LOCK:
        DATA.mkdir(parents=True, exist_ok=True)
        tmp = DATA / "profile.json.tmp"
        tmp.write_text(profile.model_dump_json(indent=2), "utf-8")
        tmp.replace(DATA / "profile.json")
