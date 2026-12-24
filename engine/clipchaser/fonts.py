"""The fonts of captions and opening texts: the ones that come with ClipChaser and the ones the streamer adds."""

import hashlib
import struct
from functools import lru_cache
from pathlib import Path

from . import config
from .media import MediaError

BUILTIN = {  # id: (file, name in the panel)
    "black": ("Montserrat-Black.ttf", "Montserrat Black"), "bold": ("Montserrat-Bold.ttf", "Montserrat"),
    "poppins": ("Poppins-Black.ttf", "Poppins"), "archivo": ("ArchivoBlack-Regular.ttf", "Archivo"),
    "anton": ("Anton-Regular.ttf", "Anton"), "bebas": ("BebasNeue-Regular.ttf", "Bebas Neue"),
    "bangers": ("Bangers-Regular.ttf", "Bangers"),
}
SAMPLE = "AEINRLKSOTMDUBY"  # common capitals: how wide this font is


def read(data: bytes) -> dict:
    """What libass and the preview need to know about a TrueType or OpenType file."""
    try:
        if data[:4] not in (b"\0\1\0\0", b"OTTO", b"true"):
            raise ValueError
        tables = {tag: data[at:at + size] for tag, _, at, size in
                  struct.iter_unpack(">4sIII", data[12:12 + 16 * struct.unpack(">H", data[4:6])[0]])}
        unit = struct.unpack(">H", tables[b"head"][18:20])[0]
        up, down = struct.unpack(">HH", tables[b"OS/2"][74:78])
        if not up + down:
            up, down = struct.unpack(">hh", tables[b"hhea"][4:8])
            down = -down
        names = _names(tables[b"name"])
        # libass finds a TrueType file by its full name and an OpenType one by its PostScript name
        name = names[6] if data[:4] == b"OTTO" else names[4]
        glyphs = _glyphs(tables[b"cmap"])
        count = struct.unpack(">H", tables[b"hhea"][34:36])[0]
        wide = [struct.unpack_from(">H", tables[b"hmtx"], 4 * min(glyphs[ord(c)], count - 1))[0] for c in SAMPLE]
        if not unit or up + down <= 0 or not name or any(c in name for c in ",{}\\\r\n"):
            raise ValueError
    except (struct.error, KeyError, ValueError, IndexError):
        raise MediaError("bad_font") from None
    line = up + down  # an ASS font size is the height of the whole line, not of the em
    return {"face": name, "em": unit / line, "baseline": up / line - 0.5, "width": sum(wide) / len(wide) / line}


def _names(table: bytes) -> dict[int, str]:
    count, start = struct.unpack(">HH", table[2:6])
    out = {}
    for platform, _, language, kind, size, at in struct.iter_unpack(">6H", table[6:6 + 12 * count]):
        if platform == 3 and (kind not in out or language == 0x409):
            out[kind] = table[start + at:start + at + size].decode("utf-16-be").strip()
    return out


def _glyphs(table: bytes) -> dict[int, int]:
    """Letter to glyph, from the format 4 table that every ordinary font has."""
    for _, _, at in struct.iter_unpack(">HHI", table[4:4 + 8 * struct.unpack(">H", table[2:4])[0]]):
        if struct.unpack_from(">H", table, at)[0] == 4:
            break
    else:
        raise ValueError
    n = struct.unpack_from(">H", table, at + 6)[0] // 2
    ends = struct.unpack_from(f">{n}H", table, at + 14)
    starts, deltas, offsets = (struct.unpack_from(f">{n}H", table, at + 16 + 2 * n * k) for k in (1, 2, 3))
    out = {}
    for c in map(ord, SAMPLE):
        i = next(i for i, end in enumerate(ends) if end >= c)
        if starts[i] > c:
            raise ValueError
        glyph = c
        if offsets[i]:
            glyph = struct.unpack_from(">H", table, at + 16 + 6 * n + 2 * i + offsets[i] + 2 * (c - starts[i]))[0]
        out[c] = (glyph + deltas[i]) & 0xFFFF
    return out


@lru_cache(maxsize=64)
def _read_file(path: Path) -> dict:
    return read(path.read_bytes())


def folder() -> Path:
    return config.DATA / "fonts"


def path_of(id: str) -> Path | None:
    if id in BUILTIN:
        return config.ASSETS / BUILTIN[id][0]
    return next((p for p in _own() if p.stem == id), None)


def _own() -> list[Path]:
    return sorted(folder().glob("own-*.?tf"), key=lambda p: p.stat().st_mtime) if folder().exists() else []


def get(id: str) -> dict:
    """The font of a style. One that was deleted since then becomes the usual one."""
    path = path_of(id) or path_of("black")
    font = _read_file(path)
    # wider than the usual font: fewer letters fit across the frame
    return {**font, "path": path, "wide": max(1.0, font["width"] / _read_file(path_of("black"))["width"])}


def every() -> list[dict]:
    ids = [(id, name) for id, (_, name) in BUILTIN.items()] + [(p.stem, _read_file(p)["face"]) for p in _own()]
    return [{"id": id, "name": name, "own": id not in BUILTIN,
             **{k: v for k, v in get(id).items() if k in ("em", "baseline", "wide")}} for id, name in ids]


def add(data: bytes) -> str:
    read(data)
    id = f"own-{hashlib.sha256(data).hexdigest()[:12]}"
    folder().mkdir(parents=True, exist_ok=True)
    (folder() / f"{id}.{'otf' if data[:4] == b'OTTO' else 'ttf'}").write_bytes(data)
    return id


def remove(id: str) -> None:
    if id not in BUILTIN and (path := path_of(id)):
        path.unlink()
