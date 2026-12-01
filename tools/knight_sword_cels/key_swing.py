# SPDX-License-Identifier: Apache-2.0
"""Export a five-pose cut from a registered knight atlas and two native effect cels."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.boxing_redraw.verify import read_timing
from tools.knight_sword_cels.build import dump, read_source
from tools.knight_sword_cels.export import write_exports
from tools.knight_sword_cels.stage import render_background
from tools.knight_sword_cels.verify import verify

SIZE = (256, 144)


def open_rgba(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as image:
        if image.format != "PNG" or image.size != size or image.mode != "RGBA" or image.n_frames != 1:
            raise ValueError(f"{path.name} must be a single {size[0]}×{size[1]} RGBA PNG")
        return image.copy()


def atlas_box(index: int, columns: int) -> tuple[int, int, int, int]:
    x, y = index % columns * SIZE[0], index // columns * SIZE[1]
    return x, y, x + SIZE[0], y + SIZE[1]


def save_layer(path: Path, frames: list[Image.Image], columns: int) -> None:
    size = SIZE[0] * columns, SIZE[1] * math.ceil(len(frames) / columns)
    sheet = Image.new("RGBA", size)
    for i, frame in enumerate(frames):
        sheet.paste(frame, atlas_box(i, columns))
    sheet.save(path)
    if open_rgba(path, size).tobytes() != sheet.tobytes():
        raise ValueError(f"{path.name} changed during PNG encoding")


def build(manifest: Path, destination: Path) -> dict:
    """Read pinned inputs, verify the saved PNGs and GIF, then publish the new directory."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    raw_manifest = manifest.read_bytes()
    cut = json.loads(raw_manifest)
    cels = cut["frames"]
    if cut["schema_version"] != 1 or cut["frame_size"] != list(SIZE) or len(cels) != 5:
        raise ValueError("Expected a version 1 cut with five 256×144 cels")
    if [i for i, cel in enumerate(cels) if "fx" in cel] != [2, 3]:
        raise ValueError("The arc and wake belong on the third and fourth cels")

    source = cut["source"]
    timing_path = read_source(manifest.parent, source["timing"])
    timing, _, source_columns = read_timing(timing_path)
    source_frames = timing["frames"]
    source_size = SIZE[0] * source_columns, SIZE[1] * math.ceil(len(source_frames) / source_columns)
    atlas = open_rgba(read_source(manifest.parent, source["atlas"]), source_size)
    stage = open_rgba(read_source(manifest.parent, source["stage"]), SIZE)
    indices = {frame["name"]: i for i, frame in enumerate(source_frames)}
    if len(indices) != len(source_frames):
        raise ValueError("The source atlas must identify each pose by a unique name")

    names, durations = [cel["name"] for cel in cels], [cel["duration_ms"] for cel in cels]
    bodies, effects, combined, layers = [], [], [], []
    for cel in cels:
        name = cel["name"]
        index = indices[name]
        record = source_frames[index]
        box = atlas_box(index, source_columns)
        body = atlas.crop(box)
        body_hash = hashlib.sha256(body.tobytes()).hexdigest()
        if record["origin"] != list(box[:2]) or record["knight_rgba_sha256"] != body_hash:
            raise ValueError(f"{name}: source atlas crop disagrees with the registered timing")

        fx = (open_rgba(read_source(manifest.parent, cel["fx"]), SIZE)
              if "fx" in cel else Image.new("RGBA", SIZE))
        mask = np.asarray(fx.getchannel("A"))
        if np.any((mask != 0) & (mask != 255)):
            raise ValueError(f"{name}: the effect has partial alpha")
        occupied = np.asarray(body.getchannel("A")) == 255
        visible = int(np.count_nonzero((mask == 255) & ~occupied))
        if "fx" in cel and not visible:
            raise ValueError(f"{name}: the entire effect is transparent or covered by the body")
        knight = Image.alpha_composite(fx, body) if "fx" in cel else body.copy()
        bodies.append(body)
        effects.append(fx)
        combined.append(knight)
        layers.append({"name": name, "source_index": index, "source_body_rgba_sha256": body_hash,
                       "visible_fx_cells": visible, "occluded_fx_cells": int(np.count_nonzero((mask == 255) & occupied))})

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".knight-keys-", dir=destination.parent) as temporary:
        output = Path(temporary) / "assets"
        columns = cut["columns"]
        timing = write_exports(output, combined, names, durations, stage, columns=columns,
                               poster_index=cut["poster_index"], shadow_frames=bodies)
        save_layer(output / "body.png", bodies, columns)
        save_layer(output / "fx.png", effects, columns)
        size = SIZE[0] * columns, SIZE[1] * timing["rows"]
        scene = open_rgba(output / "scene.png", size)
        for i, (body, knight) in enumerate(zip(bodies, combined, strict=True)):
            expected = Image.alpha_composite(render_background(body, stage), knight)
            if scene.crop(atlas_box(i, columns)).tobytes() != expected.tobytes():
                raise ValueError(f"{names[i]}: exported scene differs from body-only shadows and layered art")
        result = verify(output)
        if result["status"] != "pass":
            raise ValueError(f"Saved cut verification failed: {result['findings']}")
        result["cut_sha256"] = hashlib.sha256(raw_manifest).hexdigest()
        result["layers"] = layers
        dump(output / "verification.json", result)
        output.rename(destination)
    return timing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path, help="new directory for the verified export")
    args = parser.parse_args()
    exported = build(args.manifest, args.destination)
    print(f"{exported['frame_count']} cels, {exported['total_ms']} ms, {len(exported['palette'])} colors")
