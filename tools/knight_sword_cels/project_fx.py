"""Map the generated swipe textures onto the two authored screen-space arcs."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def sample_curve(points):
    points = np.asarray(points, dtype=float)
    t = np.linspace(0, 1, 180, endpoint=False)[:, None]
    weights = np.hstack(((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3))
    return np.vstack([weights @ points[i:i + 4] for i in range(0, len(points) - 1, 3)] + [points[-1]])


def project_brush(texture, points, width, outer_fraction, size, inks):
    # Treat each source column as a cross-section of the brush. Its alpha preserves the drawn gaps.
    bbox = texture.getchannel('A').point(lambda a: 255 if a >= 128 else 0).getbbox()
    if bbox is None:
        raise ValueError("The effect source is empty")
    path = sample_curve(points)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    # Low-pass the source markings once at their intended display size.
    brush = np.asarray(texture.crop(bbox).convert("RGBa").resize(
        (round(length[-1]) + 1, width), Image.Resampling.BOX).convert("RGBA"))
    result = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    x, y = np.meshgrid(np.arange(size[0]), np.arange(size[1]))
    locations = np.stack((x, y), axis=-1)
    # Bound the nearest-point search to the neighborhood in which ink can land.
    near = ((locations >= path.min(axis=0) - width) & (locations <= path.max(axis=0) + width)).all(axis=-1)
    positions = locations[near]
    samples = np.zeros((len(positions), 4), dtype=np.uint8)
    for start in range(0, len(positions), 512):
        pos = positions[start:start + 512]
        delta = pos[:, None] - path
        index = np.argmin(np.sum(delta ** 2, axis=2), axis=1)
        offset = pos - path[index]
        forward = np.sum(offset * tangent[index], axis=1)
        across = tangent[index, 0] * offset[:, 1] - tangent[index, 1] * offset[:, 0]
        u = np.rint(length[index] / length[-1] * (brush.shape[1] - 1)).astype(int)
        v = np.rint(across + outer_fraction * (width - 1)).astype(int)
        mask = ((v >= 0) & (v < width)
                & ~((index == 0) & (forward < -0.5))
                & ~((index == len(path) - 1) & (forward > 0.5)))
        samples[start:start + len(pos)][mask] = brush[v[mask], u[mask]]
    # Fix one shared ink ramp and binary alpha before any composition.
    solid = samples[:, 3] >= 96
    color_error = (samples[solid, None, :3].astype(float) - inks[None]) ** 2
    samples[solid, :3] = inks[np.argmin(color_error.sum(axis=2), axis=1)]
    samples[solid, 3] = 255
    samples[~solid] = 0
    result[near] = samples
    return Image.fromarray(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    inks = np.asarray([list(bytes.fromhex(value[1:])) for value in spec["inks"]])
    for name, stroke in spec["strokes"].items():
        with Image.open(args.spec.parent / stroke["source"]) as src:
            image = project_brush(src.convert("RGBA"), stroke["curve"], stroke["width"],
                                  stroke["outer_fraction"], spec["size"], inks)
        image.save(args.destination / f"{name}.png")


if __name__ == "__main__":
    main()
