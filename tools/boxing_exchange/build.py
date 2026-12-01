"""Render the complete ringside loop, split its game layers, then audit the exports."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import arena
import choreography
import effects
import fighters
from verify import verify

SCRIPTS = Path(__file__).resolve().parents[2] / "pixelwright/scripts"
sys.path.insert(0, str(SCRIPTS))
import pixelwright

SIZE = (256, 144)
SCALE = 3
COLUMNS = 6
POSTER = 23


def save_json(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


def indexed(frame, colors):
    """Encode native RGB without palette fitting; reject any undeclared sample."""
    rgb = np.asarray(frame.convert("RGB")).astype(np.uint32)
    packed = (rgb[:, :, 0] << 16) | (rgb[:, :, 1] << 8) | rgb[:, :, 2]
    if not np.isin(packed, colors).all():
        raise ValueError("Drawing introduced a color outside the declared palette")
    index = np.searchsorted(colors, packed).astype(np.uint8)
    result = Image.frombytes("P", SIZE, index.tobytes())
    palette = b"".join(int(color).to_bytes(3, "big") for color in colors)
    result.putpalette(palette.ljust(768, b"\0"))
    return result.resize((SIZE[0]*SCALE, SIZE[1]*SCALE), Image.Resampling.NEAREST)


def build(directory):
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError(f"Use a new output directory: {directory}")
    frames = choreography.timeline()
    palette = sorted({c.lower() for c in [*arena.PALETTE, *fighters.PALETTE, *effects.PALETTE]})
    palette_codes = np.array([int(color[1:], 16) for color in palette], dtype=np.uint32)
    if len(palette) > 256:
        raise ValueError("A lossless GIF requires at most 256 colors")
    spec = {"title": "Last Bell", "schema_version": 1, "frame_size": list(SIZE), "columns": COLUMNS,
            "rows": 6, "poster_frame": POSTER, "scale": SCALE, "loop": True,
            "atlas_origin": "top-left; row-major; zero-based; all layers share the same stage origin",
            "palette": palette, "frames": frames}
    save_json(directory / "animation.json", spec)
    names = ("left", "right", "duo", "arena-sheet", "effects-sheet", "scene-sheet")
    sheets = {name: Image.new("RGBA", (SIZE[0]*COLUMNS, SIZE[1]*6)) for name in names}
    playback = []
    for f in frames:
        i = f["index"]
        actors = {s: fighters.render_fighter(s, f[s]) for s in ("left", "right")}
        rear, front = f["order"]
        actors["duo"] = Image.alpha_composite(actors[rear], actors[front])
        background = effects.cast_shadows(arena.render_arena(i), f["left"], f["right"])
        flash = effects.render_effects(i, frames)
        scene = Image.alpha_composite(Image.alpha_composite(background, actors["duo"]), flash)
        layers = dict(actors, **{"arena-sheet": background, "effects-sheet": flash, "scene-sheet": scene})
        for name, layer in layers.items():
            sheets[name].paste(layer, ((i % COLUMNS)*SIZE[0], (i//COLUMNS)*SIZE[1]))
        playback.append(indexed(scene, palette_codes))
        if i == POSTER:
            scene.save(directory / "poster-native.png")
            scene.resize(playback[-1].size, Image.Resampling.NEAREST).save(directory / "poster.png")
    for name, sheet in sheets.items():
        sheet.save(directory / (name + ".png"), optimize=True)
    playback[0].save(directory / "boxing.gif", save_all=True, append_images=playback[1:],
                     duration=[f["duration_ms"] for f in frames], loop=0, optimize=False, disposal=1)
    profile_path = directory / "poster-profile.json"
    save_json(profile_path, {"schema_version": 1, "name": "Last Bell stage", "logical_size": "256x144",
                             "scale": SCALE, "alpha": "opaque", "transparent_rgb": "exact",
                             "max_colors": len(palette), "allowed_palette": palette})
    audit_dir = directory / "audit"
    pixelwright.audit_one(directory / "poster.png", pixelwright.load_profile(profile_path), profile_path, audit_dir)
    report_path = audit_dir / "report.json"
    report = json.loads(report_path.read_bytes())
    report["provenance"].update(source_path="poster.png", profile_path=profile_path.name)
    save_json(report_path, report)
    result = verify(directory, require_receipts=False)
    save_json(directory / "verification.json", result)
    files = {p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(directory.rglob("*")) if p.is_file()}
    save_json(directory / "files.json", files)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out-dir", type=Path, required=True)
    proof = build(cli.parse_args().out_dir)
    print(json.dumps({"status": proof["status"], "findings": proof["findings"]}, indent=2))
    raise SystemExit(0 if proof["status"] == "pass" else 2)
