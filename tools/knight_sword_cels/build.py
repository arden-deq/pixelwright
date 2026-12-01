"""Assemble the whole-body knight cels from the selected original drawings."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from tools.boxing_redraw.project import project, registration
from .export import write_exports
from .verify import verify


def read_source(directory, record):
    path = directory / record["source"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError(f"Artwork differs from the selected drawing: {path.name}")
    return path


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def build(manifest, destination):
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if spec["frame_size"] != [256, 144]:
        raise ValueError("This stage uses 256×144 native cels")
    cels = spec["frames"]
    paths = [read_source(manifest.parent, cel) for cel in cels]
    backdrop = read_source(manifest.parent, spec["stage"])
    source = {path.name: cel["source_landmarks"] for path, cel in zip(paths, cels, strict=True)}
    target = {path.name: cel["target_landmarks"] for path, cel in zip(paths, cels, strict=True)}
    frames = project(paths, source, targets=target, colors=spec["foreground_colors"],
                     alpha_threshold=spec["alpha_threshold"], sharpen=spec["sharpen"], max_anchor_error=0.8)
    placement = []
    for path, frame, cel in zip(paths, frames, cels, strict=True):
        fit = registration(source[path.name], target[path.name])
        y, x = np.nonzero(np.asarray(frame)[:, :, 3])
        if min(x) == 0 or min(y) == 0 or max(x) == frame.width - 1 or max(y) == frame.height - 1:
            raise ValueError(f"Drawing meets the stage border: {path.name}")
        marks = {}
        for name, point in cel["blade"].items():
            native = np.asarray(point) * fit.scale + fit.translation
            distance = float(np.hypot(x - native[0], y - native[1]).min())
            if distance > 3:
                raise ValueError(f"{path.name}: {name} is {distance:.2f} cells outside the visible drawing")
            marks[name] = {"xy": native.round(2).tolist(), "nearest_opaque_cell_distance": round(distance, 2)}
        placement.append({"name": cel["name"], "scale": fit.scale, "translation": fit.translation,
                          "bounds": [int(min(x)), int(min(y)), int(max(x)) + 1, int(max(y)) + 1],
                          "blade": marks})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".knight-build-", dir=destination.parent) as temp:
        output = Path(temp) / "assets"
        output.mkdir()
        with Image.open(backdrop) as background:
            timing = write_exports(output, frames, [c["name"] for c in cels], [c["duration_ms"] for c in cels],
                                   background.convert("RGBA"), columns=spec["columns"], poster_index=spec["poster_index"])
        result = verify(output)
        if result["status"] != "pass":
            raise ValueError(f"Saved sprite verification failed: {result['findings']}")
        dump(output / "registration.json", placement)
        dump(output / "verification.json", result)
        output.rename(destination)
    return timing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    timing = build(args.manifest, args.destination)
    print(f"{timing['frame_count']} cels, {timing['total_ms']} ms")
