# SPDX-License-Identifier: Apache-2.0
"""Static arena and floor shadows measured from a registered native fighter pair."""

from __future__ import annotations

import sys
from collections import deque
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw

if __package__ and "." in __package__:
    from ..boxing_exchange import arena
else:
    # Allow export.py to be run directly from this directory as well as via -m.
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from boxing_exchange import arena


@lru_cache(maxsize=1)
def _ring():
    frame = np.array(arena.render_arena(0))
    # Move the spectators and both far ropes back one value step. All replacements
    # are existing venue inks; the boot-level canvas retains its original values.
    stands = frame[47:99]
    original = stands.copy()
    for old, new in (
        ("skin", "bronze"),
        ("bronze", "brown"),
        ("rose", "red"),
        ("cord", "steel"),
        ("rim", "steel"),
        ("silver", "rim"),
    ):
        source = ImageColor.getcolor(arena.COLORS[old], "RGBA")
        stands[(original == source).all(axis=2)] = ImageColor.getcolor(arena.COLORS[new], "RGBA")
    return Image.fromarray(frame)


def _boot_prints(alpha):
    """Find the bottom edges of connected opaque boot shapes in the floor band."""
    # A speck beneath the feet is not a floor. Require a supported pair of neighbors.
    supported = alpha.copy()
    supported[1:] &= alpha[:-1]
    supported[0] = False
    low_rows = np.flatnonzero((supported[:, 1:] & supported[:, :-1]).any(axis=1))
    low_rows = low_rows[(low_rows >= 100) & (low_rows < 137)]
    if not low_rows.size:
        return []
    lowest = int(low_rows[-1])
    # Include short lifts while keeping the two legs of a stance disconnected.
    top = lowest - 16
    remaining = alpha[top : lowest + 1].copy()
    height, width = remaining.shape
    contacts = []
    for sy, sx in zip(*np.nonzero(remaining)):
        if not remaining[sy, sx]:
            continue
        remaining[sy, sx] = False
        cells = []
        queue = deque([(int(sy), int(sx))])
        while queue:
            y, x = queue.popleft()
            cells.append((y + top, x))
            for ny in range(max(0, y - 1), min(height, y + 2)):
                for nx in range(max(0, x - 1), min(width, x + 2)):
                    if remaining[ny, nx]:
                        remaining[ny, nx] = False
                        queue.append((ny, nx))
        if len(cells) < 12:
            continue
        sole = max(y for y, _ in cells)
        toes = [x for y, x in cells if y >= sole - 2]
        if max(toes) - min(toes) >= 2:
            contacts.append((min(toes), max(toes), sole))
    return sorted(contacts)


def render_background(pair_rgba: Image.Image) -> Image.Image:
    """Return an opaque 256×144 ring with native-cell shadows, ready to composite the pair."""
    if pair_rgba.mode != "RGBA" or pair_rgba.size != arena.SIZE:
        raise ValueError("The registered fighter pair must be a 256×144 native RGBA image")
    alpha = np.asarray(pair_rgba)[:, :, 3]
    if not ((alpha == 0) | (alpha == 255)).all():
        raise ValueError("The registered fighter pair must use binary alpha")
    ring = _ring().copy()
    contacts = _boot_prints(alpha == 255)
    if not contacts:
        return ring
    # Each fighter can stand slightly nearer the camera. With four separate boots
    # infer two planes; if boots merge, use the deepest visible support as the reference.
    pairs = (contacts[:2], contacts[2:]) if len(contacts) == 4 else (contacts,)
    draw = ImageDraw.Draw(ring)
    for pair in pairs:
        floor = min(134, max(y for _, _, y in pair))
        for left, right, sole in pair:
            lift = max(0, floor - sole)
            # A grounded foot casts the dense central contact immediately under its toe.
            # The separated, lighter patch under a lifted shoe stays on the canvas.
            center = (left + right) // 2
            y = min(floor, sole + 1) if lift <= 2 else floor
            radius = max(3, (right - left + 1) // 2 + 3 - min(lift // 2, 3))
            draw.polygon(
                [
                    (center - radius - 3, y + 1),
                    (center - radius, y - 1),
                    (center + radius, y - 1),
                    (center + radius + 4, y + 1),
                    (center + radius + 2, y + 2),
                    (center - radius + 1, y + 3),
                ],
                fill=arena.COLORS["canvas"],
            )
            draw.polygon(
                [
                    (center - radius, y),
                    (center - 2, y - 1),
                    (center + radius, y),
                    (center + radius + 2, y + 1),
                    (center + radius - 1, y + 2),
                    (center - radius + 1, y + 2),
                ],
                fill=arena.COLORS["canvas_dark"],
            )
            if lift <= 2:
                draw.line(
                    [(left, y), (right, y), (right + 1, y + 1), (center, y + 1)], fill=arena.COLORS["storm"]
                )
    return ring
