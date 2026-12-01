# SPDX-License-Identifier: Apache-2.0
"""Project a generated cloister plate and shade its flagstones under a registered cel."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

SIZE = (256, 144)
MAX_COLORS = 72


def project_stage(original: Image.Image) -> Image.Image:
    """One area-averaged native projection, followed by a deterministic undithered palette."""
    if original.convert("RGBA").getchannel("A").getextrema() != (255, 255):
        raise ValueError("The cloister plate must be fully opaque")
    native = original.convert("RGB").resize(SIZE, Image.Resampling.BOX)
    pixels = np.asarray(native).reshape(-1, 3)
    red, green, blue = pixels.T.astype(np.int32)
    accents = ((red - blue > 7) & (red > 85)) | ((green - red > 7) & (green > blue - 15) & (green > 54))
    accents |= red + green + blue > 405

    # Reserve twelve inks for the pale crescent, amber windows and ivy. A global
    # median cut spent all seventy-two entries on the much larger dark walls.
    def inks(samples, count, method):
        sample = Image.fromarray(samples[:, None, :])
        indexed = sample.quantize(count, method=method, dither=Image.Dither.NONE)
        return np.unique(np.asarray(indexed.convert("RGB")).reshape(-1, 3), axis=0)

    palette = inks(pixels, MAX_COLORS - 12, Image.Quantize.MEDIANCUT)
    if accents.any():
        palette = np.concatenate((palette, inks(pixels[accents], 12, Image.Quantize.MAXCOVERAGE)))
    unique, locations = np.unique(pixels, axis=0, return_inverse=True)
    delta = unique[:, None, :].astype(np.int32) - palette
    nearest = (delta**2).sum(axis=-1).argmin(axis=1)
    return Image.fromarray(palette[nearest[locations]].reshape(SIZE[1], SIZE[0], 3)).convert("RGBA")


def _sole_edges(mask):
    # A supported boot has several adjacent weight-bearing cells. A narrow blade tip
    # descending into this band does not provide a second planted foot.
    stable = mask[1:] & mask[:-1]
    run = stable[:, :-3] & stable[:, 1:-2] & stable[:, 2:-1] & stable[:, 3:]
    rows = np.flatnonzero(run.any(axis=1)) + 1
    rows = rows[(rows >= 112) & (rows <= 134)]
    if not len(rows):
        return []
    ground = int(rows[-1])
    band = mask[ground - 6 : ground + 1]
    occupied = np.r_[False, band.any(axis=0), False]
    edges = np.flatnonzero(occupied[1:] != occupied[:-1])
    soles = []
    for left, stop in edges.reshape(-1, 2):
        region = band[:, left:stop]
        if stop - left < 4 or np.count_nonzero(region) < 12:
            continue
        ys, xs = np.nonzero(region)
        sole = int(ys.max())
        contact = xs[ys >= sole - 1] + left
        if len(np.unique(contact)) >= 4:
            soles.append((int(contact.min()), int(contact.max()), ground - 6 + sole))
    return soles


@lru_cache(maxsize=8)
def _shadow_inks(colors):
    # Index into the actual plate palette. All 72 original colors remain available
    # and the cast shadow introduces no additional inks into the animation.
    inks = np.asarray(colors, dtype=float)
    target = inks[None, :, :] * np.array([1.0, 0.82, 0.63])[:, None, None]
    distances = np.sum((target[:, :, None, :] - inks[None, None, :, :]) ** 2, axis=-1)
    return inks[np.argmin(distances, axis=-1)].astype(np.uint8)


def render_background(knight: Image.Image, backdrop: Image.Image) -> Image.Image:
    """Return an opaque native background with shadows only; composite the knight over it."""
    if any(image.mode != "RGBA" or image.size != SIZE for image in (knight, backdrop)):
        raise ValueError("Both knight and backdrop must be native 256×144 RGBA images")
    alpha = np.asarray(knight.getchannel("A"))
    if not ((alpha == 0) | (alpha == 255)).all() or backdrop.getchannel("A").getextrema() != (255, 255):
        raise ValueError("The knight needs binary alpha and the stage must be opaque")
    soles = _sole_edges(alpha == 255)
    if not soles:
        return backdrop.copy()

    mask = Image.new("L", SIZE)
    draw = ImageDraw.Draw(mask)
    floor = max(sole for _, _, sole in soles)
    # A low, wide ambient pool follows the feet; its offset leans away from the moon.
    left = min(start for start, _, _ in soles)
    right = max(end for _, end, _ in soles)
    draw.ellipse((left - 2, floor, right + 12, floor + 5), fill=1)
    for start, end, sole in soles:
        grounded = floor - sole <= 2
        y = sole if grounded else floor
        draw.ellipse((start - 2, y - 1, end + 7, y + 3), fill=1)
        if grounded:
            draw.ellipse((start, y - 1, end + 2, y + 2), fill=2)
    result = np.array(backdrop)
    weights = np.asarray(mask)
    affected = weights != 0
    rgb = result[:, :, :3]
    colors = backdrop.getcolors(MAX_COLORS)
    if colors is None:
        raise ValueError(f"Native cloister backdrop must contain at most {MAX_COLORS} colors")
    palette = tuple(sorted(color[:3] for _, color in colors))
    ramps = _shadow_inks(palette)
    lookup = {color: index for index, color in enumerate(palette)}
    index = [lookup[tuple(pixel)] for pixel in rgb[affected]]
    rgb[affected] = ramps[weights[affected], index]
    return Image.fromarray(result)
