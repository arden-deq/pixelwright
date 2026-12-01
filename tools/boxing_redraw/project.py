"""Register complete RGBA drawings to one pixel stage with a shared foreground palette."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor


@dataclass(frozen=True)
class Registration:
    scale: float
    translation: tuple[float, float]
    anchor_errors: tuple[float, float]


def registration(source_pair, target_pair) -> Registration:
    """Least-squares positive uniform scale and translation between two pairs of pixel centers."""
    source = np.asarray(source_pair, dtype=float)
    target = np.asarray(target_pair, dtype=float)
    if (source.shape != (2, 2) or target.shape != (2, 2)
            or not np.isfinite(source).all() or not np.isfinite(target).all()):
        raise ValueError("Each landmark pair needs two finite (x, y) coordinates")
    ds, dt = source[1] - source[0], target[1] - target[0]
    distance_squared = float(ds @ ds)
    if distance_squared == 0:
        raise ValueError("Source landmark centers must be distinct")
    scale = float(ds @ dt) / distance_squared
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("The landmark pairs must describe a positive uniform scale in the same orientation")
    offset = target.mean(axis=0) - scale * source.mean(axis=0)
    err = np.linalg.norm(source * scale + offset - target, axis=1)
    return Registration(scale, tuple(map(float, offset)), tuple(map(float, err)))


def _integrate_cells(plane, edges):
    """Integrate a piecewise-constant plane along axis 0, transparent outside its extent."""
    # Evaluate a prefix integral at the exact fractional source edges, then
    # subtract neighboring values. Memory follows the source, even far offstage.
    edges = np.clip(edges, 0, len(plane))
    stops = edges.astype(np.intp)
    prefix = np.empty((len(plane) + 1, plane.shape[1]), dtype=np.float64)
    prefix[0] = 0.0
    np.cumsum(plane, axis=0, dtype=np.float64, out=prefix[1:])
    at_edges = prefix[stops] + (edges - stops)[:, None] * plane[np.minimum(stops, len(plane) - 1)]
    return np.diff(at_edges, axis=0)


def _four_neighbors(array):
    """Sum four edge-sharing cells, with zero weight outside the stage."""
    height, width = array.shape[:2]
    padded = np.zeros((height + 2, width + 2, *array.shape[2:]), dtype=array.dtype)
    padded[1:-1, 1:-1] = array
    return padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]


def _stage(source, fit, size, threshold, sharpen):
    w, h = size
    dx, dy = fit.translation
    # Input landmarks describe pixel centers. Integer BOX edges sit half a
    # pixel to their left/top in that coordinate system.
    x = (np.arange(w + 1) - dx - 0.5) / fit.scale + 0.5
    y = (np.arange(h + 1) - dy - 0.5) / fit.scale + 0.5

    def area(plane):
        return _integrate_cells(_integrate_cells(plane.T, x).T, y)

    alpha = source[:, :, 3].astype(np.float64) / 255
    mass = area(alpha)
    # Round source alpha coverage to the nearest RGBA8 value before thresholding.
    opaque = (mass > 0) & (mass * fit.scale**2 * 255 >= threshold - 0.5)
    rgb = np.zeros((h, w, 3), dtype=np.float64)
    for channel in range(3):
        premultiplied = area(source[:, :, channel] * alpha)
        rgb[:, :, channel][opaque] = premultiplied[opaque] / mass[opaque]
    if sharpen:
        # Blend only retained foreground neighbors, weighted by their BOX
        # coverage. Isolated cells keep their source color.
        weight = np.where(opaque, np.clip(mass * fit.scale**2, 0, 1), 0)[:, :, None]
        total = _four_neighbors(weight)
        mean = np.divide(_four_neighbors(rgb * weight), total, out=rgb.copy(), where=total > 0)
        rgb += sharpen * (rgb - mean)
    output = np.zeros((h, w, 4), dtype=np.uint8)
    output[opaque, :3] = np.rint(rgb[opaque]).clip(0, 255)
    output[opaque, 3] = 255
    return output


def _learn_palette(rgb, colors):
    # The training image consists solely of visible samples. Their frequency
    # is preserved, so no transparent background competes with the figures.
    image = Image.fromarray(rgb.reshape(-1, 1, 3))
    indexed = image.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    entries = np.array(indexed.getpalette(), dtype=np.uint8).reshape(-1, 3)
    return entries[np.unique(np.asarray(indexed))]


def _fixed_palette(palette):
    entries = [ImageColor.getrgb(c) if isinstance(c, str) else tuple(c) for c in palette]
    values = np.asarray(entries)
    if (values.ndim != 2 or values.shape[1] != 3 or not 1 <= len(values) <= 256
            or not np.issubdtype(values.dtype, np.integer) or np.any((values < 0) | (values > 255))):
        raise ValueError("Explicit palette needs 1..256 RGB8 colors")
    return values.astype(np.uint8)


def _map_palette(frame, palette):
    opaque = frame[:, :, 3] == 255
    unique, inverse = np.unique(frame[opaque, :3], axis=0, return_inverse=True)
    nearest = np.empty_like(unique)
    ink = palette.astype(np.int32)
    for i in range(0, len(unique), 1024):
        diff = unique[i:i+1024, None, :] - ink[None, :, :]
        nearest[i:i+1024] = palette[np.argmin((diff * diff).sum(axis=2), axis=1)]
    frame[opaque, :3] = nearest[inverse]
    return Image.fromarray(frame)


def project(paths, landmarks, target=((70, 129), (189, 129)), *, targets=None, size=(256, 144),
            colors=48, palette=None, palette_reference=None, alpha_threshold=128, max_anchor_error=None,
            sharpen=0.0):
    """Return stage-sized RGBA images in input order, without writing files.

    landmarks maps each input basename to [(left_x, left_y), (right_x, right_y)]
    in its decoded PNG. targets optionally overrides the target pair by basename
    for choreographed movement. Baselines at different inclinations generally
    leave a registration residual. Set max_anchor_error (in output cells) to
    reject that case above a chosen tolerance.

    Alpha-ready full frames receive one BOX projection with premultiplied RGB
    and binary coverage. RGB under transparency is zero. No connected
    components are removed. The default learns one palette from all projected
    foregrounds. Supply explicit RGB8 entries through palette, or train on the
    visible colors of a common RGBA PNG via palette_reference. Set sharpen to
    a positive unsharp-mask strength to accent native foreground edges before
    palette selection and mapping.
    """
    if (len(size) != 2 or any(type(v) is not int or v < 1 for v in size)
            or type(colors) is not int or not 1 <= colors <= 256
            or type(alpha_threshold) is not int or not 1 <= alpha_threshold <= 255):
        raise ValueError("Stage size must be positive, colors 1..256, and alpha_threshold 1..255")
    if max_anchor_error is not None and (not np.isfinite(max_anchor_error) or max_anchor_error < 0):
        raise ValueError("max_anchor_error must be nonnegative and finite")
    if not np.isfinite(sharpen) or sharpen < 0:
        raise ValueError("sharpen must be nonnegative and finite")
    if palette is not None and palette_reference is not None:
        raise ValueError("Choose an explicit palette or a reference PNG")
    frames = []
    targets = {} if targets is None else targets
    for path in map(Path, paths):
        if path.name not in landmarks:
            raise ValueError(f"{path.name}: missing source landmarks")
        fit = registration(landmarks[path.name], targets.get(path.name, target))
        if max_anchor_error is not None and max(fit.anchor_errors) > max_anchor_error:
            raise ValueError(f"{path.name}: anchor residual {max(fit.anchor_errors):.3f} stage pixels")
        with Image.open(path) as image:
            frame = _stage(np.asarray(image.convert("RGBA")), fit, size, alpha_threshold, sharpen)
        if not frame[:, :, 3].any():
            raise ValueError(f"{path.name}: projected frame has no visible foreground")
        frames.append(frame)
    if not frames:
        raise ValueError("At least one source frame is required")
    if palette is not None:
        shared = _fixed_palette(palette)
    elif palette_reference is not None:
        with Image.open(palette_reference) as image:
            ref = np.asarray(image.convert("RGBA"))
        visible = ref[ref[:, :, 3] >= alpha_threshold, :3]
        if not len(visible):
            raise ValueError("Palette reference has no visible samples at the alpha threshold")
        shared = _learn_palette(visible, colors)
    else:
        pooled = np.concatenate([frame[frame[:, :, 3] == 255, :3] for frame in frames])
        shared = _learn_palette(pooled, colors)
    return [_map_palette(frame, shared) for frame in frames]
