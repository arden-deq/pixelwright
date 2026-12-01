"""Rebuild Last Bell from independently drawn full-frame PNG cels."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

if __package__:
    from .export import write_exports
    from .identity import identity_report
    from .project import project, registration
    from .verify import verify
else:
    from export import write_exports
    from identity import identity_report
    from project import project, registration
    from verify import verify


def record(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def build(manifest, destination):
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if spec["frame_size"] != [256, 144]:
        raise ValueError("This stage uses 256×144 cels")
    cels = spec["frames"]
    paths = [manifest.parent / cel["source"] for cel in cels]
    for path, cel in zip(paths, cels, strict=True):
        if hashlib.sha256(path.read_bytes()).hexdigest() != cel["sha256"]:
            raise ValueError(f"Source drawing changed: {path.name}")
    landmarks = {p.name: c["source_soles"] for p, c in zip(paths, cels, strict=True)}
    targets = {p.name: c["stage_soles"] for p, c in zip(paths, cels, strict=True)}
    frames = project(paths, landmarks, targets=targets, colors=spec["foreground_colors"],
                     alpha_threshold=spec["alpha_threshold"], sharpen=spec["sharpen"], max_anchor_error=0.65)
    names = [cel["name"] for cel in cels]
    id_result = identity_report(frames, names)
    if id_result["status"] == "fail":
        raise ValueError(f"Character markers failed inspection: {id_result['findings']}")
    placement = []
    for p, frame in zip(paths, frames, strict=True):
        fit = registration(landmarks[p.name], targets[p.name])
        y, x = np.nonzero(np.asarray(frame)[:, :, 3])
        if min(x) == 0 or min(y) == 0 or max(x) == frame.width - 1 or max(y) == frame.height - 1:
            raise ValueError(f"Foreground touches the edge of the frame: {p.name}")
        distances = [float(np.sqrt(((x - tx) ** 2 + (y - ty) ** 2).min())) for tx, ty in targets[p.name]]
        if max(distances) > 2.5:
            raise ValueError(f"Visible sole misses its planned stage mark: {p.name} {distances}")
        placement.append({
            "source": p.name,
            "uniform_scale": fit.scale,
            "translation": fit.translation,
            "fit_residual_in_cells": fit.anchor_errors,
            "nearest_visible_cell_to_sole_marks": distances,
            "foreground_bbox": [int(min(x)), int(min(y)), int(max(x)) + 1, int(max(y)) + 1],
        })
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Use a new output directory: {destination}")
    with TemporaryDirectory(prefix=".boxing-redraw-", dir=destination.parent) as tmp:
        out = Path(tmp) / "assets"
        timing = write_exports(out, frames, names, [c["duration_ms"] for c in cels], columns=spec["columns"])
        result = verify(out)
        if result["status"] != "pass":
            raise ValueError(f"Decoded assets failed inspection: {result['findings']}")
        record(out / "verification.json", result)
        record(out / "identity.json", id_result)
        record(out / "registration.json", placement)
        out.rename(destination)
    return timing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = build(args.manifest, args.destination)
    print(f"{result['frame_count']} cels, {result['total_ms']} ms")
