# SPDX-License-Identifier: Apache-2.0
"""Export registered knight cels, an exact-color playback GIF, and an audited poster."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

if __package__:
    from .stage import render_background
else:
    from stage import render_background

if __package__ and "." in __package__:
    from ..boxing_redraw import export as raster
else:
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from boxing_redraw import export as raster

from pixelwright import audit_one, load_profile


def write_exports(output: Path, frames: list[Image.Image], names: list[str], durations: list[int],
                  background: Image.Image, *, columns: int, poster_index: int,
                  shadow_frames: list[Image.Image] | None = None) -> dict:
    """Save native atlases, 3× playback and poster. Optional clean body cels determine boot shadows."""
    count = len(frames)
    if not count or len(names) != count or len(durations) != count:
        raise ValueError("Supply one name and playback duration for each knight cel")
    casters = frames if shadow_frames is None else shadow_frames
    if len(casters) != count:
        raise ValueError("Supply one shadow caster for each knight cel")
    if type(columns) is not int or not 1 <= columns <= 128:
        raise ValueError("Atlas columns must be an integer in 1..128")
    if type(poster_index) is not int or not 0 <= poster_index < count:
        raise ValueError("poster_index must select an existing cel")
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("Each cel needs a nonempty name")
    if any(type(ms) is not int or not 10 <= ms <= 655350 or ms % 10 for ms in durations):
        raise ValueError("Exact GIF durations must be multiples of 10 ms in 10..655350")
    if (background.mode != "RGBA" or background.size != raster.SIZE
            or background.getchannel("A").getextrema() != (255, 255)):
        raise ValueError("The backdrop must be opaque 256×144 RGBA")

    width, height = raster.SIZE
    rows = (count + columns - 1) // columns
    size = (width * columns, height * rows)
    knight_sheet, scene_sheet = (Image.new("RGBA", size) for _ in range(2))
    scenes, records, visible_colors = [], [], set()
    for index, knight in enumerate(frames):
        if knight.mode != "RGBA" or knight.size != raster.SIZE:
            raise ValueError(f"Cel {index} must be 256×144 RGBA")
        alpha = np.asarray(knight.getchannel("A"))
        if np.any((alpha != 0) & (alpha != 255)):
            raise ValueError(f"Cel {index} contains partial alpha")
        stage = render_background(casters[index], background)
        if stage.size != raster.SIZE or stage.mode != "RGBA" or stage.getchannel("A").getextrema() != (255, 255):
            raise ValueError(f"Cel {index} produced an invalid stage")
        scene = Image.alpha_composite(stage, knight)
        visible_colors.update(np.unique(raster._packed(scene)).tolist())
        if len(visible_colors) > 256:
            raise ValueError(f"Shared GIF palette exceeds 256 colors at cel {index} ({len(visible_colors)} colors)")
        origin = (index % columns * width, index // columns * height)
        knight_sheet.paste(knight, origin)
        scene_sheet.paste(scene, origin)
        scenes.append(scene)
        records.append({"index": index, "name": names[index], "duration_ms": durations[index], "origin": list(origin),
                        "knight_rgba_sha256": hashlib.sha256(knight.tobytes()).hexdigest(),
                        "scene_rgba_sha256": hashlib.sha256(scene.tobytes()).hexdigest()})

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    colors = np.array(sorted(visible_colors), dtype=np.uint32)
    palette = [f"#{c:06x}" for c in colors]
    poster = scenes[poster_index]
    enlarged = poster.resize(raster.PLAYBACK_SIZE, Image.Resampling.NEAREST)
    with TemporaryDirectory(prefix=".knight-export-", dir=output) as work:
        staged = Path(work)
        for name, image in (("knight.png", knight_sheet), ("scene.png", scene_sheet),
                            ("poster-native.png", poster), ("poster.png", enlarged)):
            image.save(staged / name)
            raster._verify_png(staged / name, image)
        gif = staged / "swing.gif"
        raster._write_gif(gif, scenes, colors, durations)
        encoded = raster._verify_gif(gif, scenes, list(durations))
        profile = {"schema_version": 1, "name": "Knight sword cel poster", "logical_size": f"{width}x{height}",
                   "scale": raster.SCALE, "alpha": "opaque", "transparent_rgb": "exact", "max_colors": len(palette),
                   "allowed_palette": palette}
        profile_path = staged / "poster-profile.json"
        raster._json(profile_path, profile)
        audit = staged / "audit"
        status = audit_one(staged / "poster.png", load_profile(profile_path), profile_path, audit)
        if status["status"] != "pass" or not (audit / "grid_overlay.png").is_file():
            raise ValueError("Poster failed its Pixelwright profile audit")
        report_path = audit / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["provenance"].update(source_path="poster.png", profile_path=profile_path.name)
        raster._json(report_path, report)
        timing = {"schema_version": 1, "frame_size": list(raster.SIZE), "scale": raster.SCALE, "columns": columns,
                  "rows": rows, "frame_count": count, "names": list(names), "durations_ms": list(durations),
                  "loop": True, "encoded_durations_ms": encoded, "total_ms": sum(durations),
                  "poster_frame": poster_index, "palette": palette, "frames": records}
        raster._json(staged / "timing.json", timing)
        files = list(staged.iterdir())
        for file in files:
            target = output / file.name
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Export already exists: {target}")
        moved = []
        try:
            for file in files:
                file.rename(output / file.name)
                moved.append(file.name)
        except OSError:
            for name in reversed(moved):
                (output / name).rename(staged / name)
            raise
    return timing
