"""Export original, whole-canvas boxer poses and verify the decoded delivery files."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import GifImagePlugin, Image

if __package__:
    from .stage import render_background
else:
    from stage import render_background

SCRIPTS = Path(__file__).resolve().parents[2] / "pixelwright/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import pixelwright


SIZE = (256, 144)
SCALE = 3
PLAYBACK_SIZE = (SIZE[0] * SCALE, SIZE[1] * SCALE)
OUTPUTS = ("fighters.png", "scene.png", "boxing.gif", "poster-native.png", "poster.png",
           "poster-profile.json", "audit", "timing.json")


def _json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _packed(image):
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint32)
    return (rgb[:, :, 0] << 16) | (rgb[:, :, 1] << 8) | rgb[:, :, 2]


def _write_gif(path, scenes, colors, durations):
    """Write each hold explicitly with one global color table, including identical poses."""
    table = b"".join(int(c).to_bytes(3, "big") for c in colors).ljust(768, b"\0")
    with path.open("xb") as stream:
        for i, (scene, duration) in enumerate(zip(scenes, durations, strict=True)):
            indices = np.searchsorted(colors, _packed(scene)).astype(np.uint8)
            frame = Image.frombytes("P", SIZE, indices.tobytes())
            frame.putpalette(table)
            frame = frame.resize(PLAYBACK_SIZE, Image.Resampling.NEAREST)
            if i == 0:
                header, _ = GifImagePlugin.getheader(frame, info={"loop": 0, "optimize": False})
                stream.writelines(header)
            stream.writelines(GifImagePlugin.getdata(frame, duration=duration, disposal=1,
                                                     include_color_table=False, optimize=False))
        stream.write(b";")


def _verify_gif(path, scenes, durations):
    actual = []
    with Image.open(path) as gif:
        if gif.format != "GIF" or gif.size != PLAYBACK_SIZE or gif.n_frames != len(scenes) or gif.info.get("loop") != 0:
            raise ValueError("Saved animation has incorrect dimensions, frame count or loop")
        for i, scene in enumerate(scenes):
            gif.seek(i)
            expected = scene.resize(PLAYBACK_SIZE, Image.Resampling.NEAREST)
            if gif.convert("RGBA").tobytes() != expected.tobytes():
                raise ValueError(f"GIF pixels changed in frame {i}")
            actual.append(gif.info.get("duration"))
    if actual != durations:
        raise ValueError("Encoded GIF durations differ from the requested timing")
    return actual


def _verify_png(path, image):
    with Image.open(path) as saved:
        if (saved.format != "PNG" or saved.n_frames != 1 or saved.size != image.size
                or saved.convert("RGBA").tobytes() != image.tobytes()):
            raise ValueError(f"Saved PNG dimensions or pixels differ: {path.name}")


def _poster_index(names):
    for keyword in ("contact", "impact", "cross", "hook", "jab", "strike", "punch"):
        for i, name in enumerate(names):
            if keyword in name.casefold():
                return i
    return len(names) // 2


def _build(out, frames, names, durations, columns):
    rows = (len(frames) + columns - 1) // columns
    sheet_size = (columns * SIZE[0], rows * SIZE[1])
    fighters, stage_sheet = (Image.new("RGBA", sheet_size) for _ in range(2))
    colors = set()
    scenes, slots = [], []
    for i, pair in enumerate(frames):
        if pair.mode != "RGBA" or pair.size != SIZE:
            raise ValueError(f"Frame {i} must be 256×144 native RGBA")
        alpha = np.asarray(pair.getchannel("A"))
        if np.any((alpha != 0) & (alpha != 255)):
            raise ValueError(f"Frame {i} has partial alpha")
        background = render_background(pair)
        if background.size != SIZE or background.mode != "RGBA" or background.getchannel("A").getextrema() != (255, 255):
            raise ValueError(f"Background {i} must be opaque native RGBA")
        scene = Image.alpha_composite(background, pair)
        colors.update(np.unique(_packed(scene)).tolist())
        if len(colors) > 256:
            raise ValueError(f"Shared GIF palette exceeds 256 colors at frame {i} ({len(colors)} visible colors)")
        origin = (i % columns * SIZE[0], i // columns * SIZE[1])
        fighters.paste(pair, origin)
        stage_sheet.paste(scene, origin)
        scenes.append(scene)
        slots.append({"index": i, "name": names[i], "duration_ms": durations[i], "origin": list(origin),
                      "fighters_rgba_sha256": hashlib.sha256(pair.tobytes()).hexdigest(),
                      "scene_rgba_sha256": hashlib.sha256(scene.tobytes()).hexdigest()})
    colors = np.array(sorted(colors), dtype=np.uint32)
    poster_index = _poster_index(names)
    poster = scenes[poster_index]
    for name, image in (("fighters.png", fighters), ("scene.png", stage_sheet), ("poster-native.png", poster),
                        ("poster.png", poster.resize(PLAYBACK_SIZE, Image.Resampling.NEAREST))):
        image.save(out / name)
        _verify_png(out / name, image)

    _write_gif(out / "boxing.gif", scenes, colors, durations)
    verified_durations = _verify_gif(out / "boxing.gif", scenes, durations)
    palette = [f"#{c:06x}" for c in colors]
    profile = {"schema_version": 1, "name": "Boxing redraw poster", "logical_size": "256x144", "scale": SCALE,
               "alpha": "opaque", "transparent_rgb": "exact", "max_colors": len(palette), "allowed_palette": palette}
    profile_path = out / "poster-profile.json"
    _json(profile_path, profile)
    audit = out / "audit"
    verdict = pixelwright.audit_one(out / "poster.png", pixelwright.load_profile(profile_path), profile_path, audit)
    if verdict["status"] != "pass" or not (audit / "grid_overlay.png").is_file():
        raise ValueError("Poster did not pass the Pixelwright profile audit")
    # The staged directory is temporary. Preserve input hashes and record the final relative paths.
    report_path = audit / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["provenance"].update(source_path="poster.png", profile_path=profile_path.name)
    _json(report_path, report)
    timing = {"schema_version": 1, "frame_size": list(SIZE), "scale": SCALE, "columns": columns, "rows": rows,
              "frame_count": len(frames), "names": names, "durations_ms": durations, "loop": True,
              "encoded_durations_ms": verified_durations, "total_ms": sum(durations), "poster_frame": poster_index,
              "palette": palette, "frames": slots}
    _json(out / "timing.json", timing)
    return timing


def write_exports(directory: Path, frames: list[Image.Image], names: list[str], durations: list[int],
                  *, columns: int = 4) -> dict:
    """Publish verified outputs into a directory that may already contain upstream generation evidence."""
    if type(columns) is not int or not 1 <= columns <= 128:
        raise ValueError("Atlas columns must be an integer in 1..128")
    if not frames or len(frames) != len(names) or len(names) != len(durations):
        raise ValueError("Supply one name and duration for each nonempty frame list")
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("Each frame needs a nonempty name")
    if any(type(ms) is not int or not 10 <= ms <= 655350 or ms % 10 for ms in durations):
        raise ValueError("Exact GIF durations must be multiples of 10 ms in the range 10..655350")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / ".boxing-export.lock"
    with lock.open("x"):
        pass
    try:
        for name in OUTPUTS:
            target = directory / name
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Export already exists: {target}")
        with TemporaryDirectory(prefix=".boxing-export-", dir=directory) as tmp:
            staged = Path(tmp)
            timing = _build(staged, frames, list(names), list(durations), columns)
            moved = []
            try:
                for name in OUTPUTS:
                    (staged / name).rename(directory / name)
                    moved.append(name)
            except OSError:
                for name in reversed(moved):
                    (directory / name).rename(staged / name)
                raise
            return timing
    finally:
        lock.unlink(missing_ok=True)
