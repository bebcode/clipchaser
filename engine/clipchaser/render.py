"""Turn a cut of the stream into the finished vertical video."""

import shutil
from pathlib import Path

from . import config, fonts
from .captions import (
    AVATAR,
    CAM_H,
    CARD_IN,
    CARD_RISE,
    CLICK_BELL,
    CLICK_SUBSCRIBE,
    OUTRO_LEN,
    OUTRO_Y,
    H,
    W,
    build_ass,
    censor,
    kept_parts,
    opening_of,
    output_time,
    style_of,
)
from .config import ASSETS, Profile
from .media import Context, MediaError, duration_of, ffmpeg, has_audio

SEEK_EARLY = 3  # seconds
HIDE = 48  # pixels of the stream that become one point in a hidden box
STEREO = "aformat=sample_rates=48000:channel_layouts=stereo"
SOUNDS = ASSETS / "sounds"  # CREDITS.md in there says where each one comes from
OPENINGS = ("whoosh", "slam", "boom", "pop", "notify")


def sound_file(name: str) -> Path | None:
    file = config.sound_path() if name == "own" else SOUNDS / f"{name}.flac" if name in OPENINGS else None
    return file if file and file.exists() else None


def save_sound(data: bytes) -> None:
    """Keep three seconds of any uploaded sound, from where it can be heard."""
    config.DATA.mkdir(parents=True, exist_ok=True)
    new, part = config.DATA / "opening.upload", config.DATA / "opening.part.wav"
    try:
        new.write_bytes(data)
        ffmpeg(["-protocol_whitelist", "file", "-i", new, "-vn", "-t", 3, "-af",
                f"{STEREO},silenceremove=start_periods=1:start_threshold=-45dB,afade=out:st=2.8:d=0.2", part], Context())
        duration_of(part)
        part.replace(config.sound_path())
    except MediaError:
        raise MediaError("bad_sound") from None
    finally:
        new.unlink(missing_ok=True)
        part.unlink(missing_ok=True)


def even(value: float) -> int:
    return max(2, int(value) // 2 * 2)


def hidden(boxes: list[list[int]]) -> str:
    """Make parts of the stream unreadable. So few points are left of a box that nothing can bring it back; the
    preview (stage.ts) does the same."""
    graph = ""
    for i, (x, y, w, h) in enumerate(boxes):
        x, y, w, h = x // 2 * 2, y // 2 * 2, even(w), even(h)
        points = f"{max(2, round(w / HIDE))}:{max(2, round(h / HIDE))}"
        graph += (f",split[whole{i}][part{i}];[part{i}]crop={w}:{h}:{x}:{y},scale={points}:flags=area,"
                  f"scale={w}:{h}:flags=bilinear[soft{i}];[whole{i}][soft{i}]overlay={x}:{y}")
    return graph


def video_graph(layout: str, cam: list[int] | None, game_x: float, hide: list[list[int]] = ()) -> str:
    """Everything below the subtitles. Takes [src], gives [pic]."""
    base = "[src]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:-1:-1,setsar=1" + hidden(hide)
    if layout == "cam" and cam:
        x, y, w, h = cam
        w, h = min(even(w), 1920), min(even(h), 1080)
        x, y = min(max(0, x), 1920 - w), min(max(0, y), 1080 - h)
        game_h = H - CAM_H
        crop_w = even(1080 * W / game_h)
        return (f"{base},split[a][b];[a]crop={w}:{h}:{x}:{y},scale={W}:{CAM_H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{CAM_H}[cam];[b]crop={crop_w}:1080:{int((1920 - crop_w) * game_x)}:0,scale={W}:{game_h}[game];"
                f"[cam][game]vstack[pic]")
    if layout == "fill":
        crop_w = even(1080 * W / H)
        return f"{base},crop={crop_w}:1080:{int((1920 - crop_w) * game_x)}:0,scale={W}:{H}[pic]"
    # blurring a small copy looks the same and costs a fraction of the time
    return (f"{base},split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=7:2,"
            f"eq=brightness=-0.08,scale={W}:{H}[bg];[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-120[pic]")


def lift(light: float) -> str:
    """Brighten dark scenes: x + light*x*(1-x), twice. The panel's preview (stage.ts) does the same."""
    lut = ":".join(f"{c}='val+{light:.3f}*val*(maxval-val)/maxval'" for c in "rgb")
    return f"format=gbrp,lutrgb={lut},lutrgb={lut},format=yuv420p,"


def render(src: Path, out: Path, work: Path, edit: dict, profile: Profile, avatar: Path | None, ctx: Context) -> None:
    parts = kept_parts(edit)
    length = sum(b - a for a, b in parts)
    total = length + (OUTRO_LEN if profile.outro else 0)
    layout = "blur" if edit["layout"] == "cam" and not edit["cam"] else edit["layout"]
    beeps = [(output_time(w["start"], parts), output_time(w["end"], parts))
             for w in censor(edit["words"], profile, edit.get("censor"))[1]]
    beeps = [(a, b) for a, b in beeps if b - a > 0.02]  # the others are outside the clip
    use_avatar = bool(profile.outro and avatar and avatar.exists())
    work.mkdir(parents=True, exist_ok=True)
    folder = work / "fonts"  # relative names: ffmpeg's filter syntax and Windows drive letters do not mix
    folder.mkdir(exist_ok=True)
    opening, cues = opening_of(edit, profile), []
    for font in {"black", style_of(edit, profile).font, opening.font if opening else "black"}:
        shutil.copy(fonts.get(font)["path"], folder)
    (work / "clip.ass").write_text(build_ass(edit, profile, layout, use_avatar), "utf-8")

    # Seeking lands on a video keyframe, and up to a second of the sound before the next one gets lost.
    # So every kept part is opened a little early and trimmed to the exact start in the graph.
    n, sound = len(parts), has_audio(src)
    inputs, graph, pads = [], [], ""
    for i, (a, b) in enumerate(parts):
        early = max(0, a - SEEK_EARLY)
        inputs += ["-ss", early, "-t", b - early, "-i", src]
        graph.append(f"[{i}:v]trim=start={a - early:.3f},setpts=PTS-{a - early:.3f}/TB[v{i}]")
        pads += f"[v{i}]"
        if sound:
            graph.append(f"[{i}:a]atrim=start={a - early:.3f},asetpts=PTS-{a - early:.3f}/TB[a{i}]")
            pads += f"[a{i}]"
    graph.append(f"{pads}concat=n={n}:v=1:a={int(sound)}[cut]{'[said]' if sound else ''}")
    light = lift(edit["light"]) if edit.get("light") else ""
    freeze = f"tpad=stop_mode=clone:stop_duration={OUTRO_LEN}," if profile.outro else ""
    graph += [f"[cut]{freeze}setpts=PTS-STARTPTS[src]", video_graph(layout, edit["cam"], edit["game_x"], edit.get("hide", ())),
              f"[pic]{light}ass=clip.ass:fontsdir=fonts{'[drawn]' if use_avatar else '[v]'}"]
    if use_avatar:
        inputs += ["-loop", 1, "-t", total, "-i", avatar]
        cx, size = AVATAR
        rise = f"{CARD_RISE}*pow(1-clip((t-{length})/{CARD_IN},0,1),3)"  # with the card, as captions.arrive draws it
        top = f"{OUTRO_Y - size // 2}+{rise}"
        graph.append(f"[{n}:v]scale={size}:{size},format=rgba,fade=in:st={length}:d={CARD_IN}:alpha=1,"
                     f"fade=out:st={total - 0.2}:d=0.2:alpha=1[logo];"
                     f"[drawn][logo]overlay=x={cx - size // 2}:y='{top}':enable='gte(t,{length})':shortest=0[v]")

    voice = f"[said]{STEREO},apad" if sound else f"anullsrc=r=48000:cl=stereo,{STEREO}"
    mix = []
    if beeps:
        on = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in beeps)
        voice += f",volume=0:enable='{on}'"
        mix.append(f"aevalsrc='0.16*sin(2*PI*1000*t)*({on})':s=48000:d={total},{STEREO}")
    if opening and (file := sound_file(opening.sound)):
        cues.append((file, 0, opening.volume))
    if profile.outro:
        cues += [(SOUNDS / f"{name}.flac", length + at, volume)
                 for name, at, volume in (("click", CLICK_SUBSCRIBE, 0.5), ("click", CLICK_BELL, 0.5), ("bell", CLICK_BELL, 0.3))]
    for i, (file, at, volume) in enumerate(cues):
        inputs += ["-i", file]
        mix.append(f"[{n + use_avatar + i}:a]{STEREO},volume={volume},adelay={int(at * 1000)}:all=1")
    graph.append(f"{voice},atrim=0:{total}[voice]")
    graph += [f"{m}[m{i}]" for i, m in enumerate(mix)]
    names = "".join(f"[m{i}]" for i in range(len(mix)))
    graph.append(f"[voice]{names}amix=inputs={len(mix) + 1}:duration=first:normalize=0,alimiter=limit=0.97[a]" if mix
                 else "[voice]anull[a]")
    part = out.with_suffix(".part.mp4")  # a killed render must not look finished
    try:
        ffmpeg([*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-t", total,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", part], ctx, total, "render", cwd=work)
        part.replace(out)
    finally:
        part.unlink(missing_ok=True)
