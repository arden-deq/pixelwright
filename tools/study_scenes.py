#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build three seeded scenes, measure occlusion and repair framing against a frozen brief."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixelwright" / "scripts"))
import pixel_layers

ROLES = [
    "ink",
    "deep",
    "shadow",
    "rock",
    "edge",
    "sky",
    "haze",
    "cloud",
    "moon",
    "pine",
    "teal",
    "brass",
    "copper",
    "lamp",
    "white",
]
PALETTES = {
    "amber-fog": "182438 26354b 38475c 56647a 8d8190 585b86 a27d91 deb39f f9d6a1 254857 458382 b78256 d89862 f9c36d fff3cc",
    "blue-hour": "171c37 272c50 393f67 526589 8897aa 364269 727da0 a4afbc deeedc 245160 459298 9b6759 d29272 f5bb7b fff0c9",
    "green-squall": "152c36 213e48 345969 557780 83a698 476c73 80a39e b3c5ac d9dbad 285453 509382 926e51 c18d66 f7bc6b fff0cc",
    "violet-dusk": "201d38 362a49 513955 75506a ad818c 614b78 a37791 d89c9c f6c7a1 344353 53777c a77352 c78c68 f5bd74 fff0ce",
}
KINDS = ("viaduct", "observatory", "harbor")


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Ink:
    """Paint opaque palette entries on a transparent logical canvas."""

    def __init__(self, size, palette):
        self.image = Image.new("RGBA", size)
        self.draw = ImageDraw.Draw(self.image)
        self.palette = palette

    def polygon(self, color, points):
        self.draw.polygon(points, fill=self.palette[color])

    def line(self, color, points, width=1):
        self.draw.line(points, fill=self.palette[color], width=width)

    def rect(self, color, box):
        self.draw.rectangle(box, fill=self.palette[color])

    def oval(self, color, box):
        self.draw.ellipse(box, fill=self.palette[color])

    def dot(self, color, x, y):
        self.draw.point((x, y), fill=self.palette[color])


def plan_cases(seed):
    rng = random.Random(seed)
    scales = rng.sample([3, 4, 5, 6], 3)
    palettes = rng.sample(list(PALETTES), 3)
    sizes = rng.sample([(120, 76), (144, 88), (128, 84), (152, 92)], 3)
    plans = []
    for kind, (w, h), theme, scale in zip(KINDS, sizes, palettes, scales):
        x = rng.randint(w * 2 // 5, w * 3 // 5)
        y = h * 2 // 3 + rng.randrange(0, 4)
        if kind == "viaduct":
            light = [[x + 13, y - 7], [x + 14, y - 7]]
            joints = [
                ([x - 7, y - 1], "ink", [x - 7, y], "brass"),
                ([x + 5, y - 1], "ink", [x + 5, y], "brass"),
            ]
        elif kind == "observatory":
            light = [[x + 9, y - 22], [x + 10, y - 22]]
            joints = [
                ([x - 4, y - 1], "ink", [x - 4, y], "brass"),
                ([x + 4, y - 1], "ink", [x + 4, y], "brass"),
            ]
        else:
            light = [[x - 1, y - 25], [x, y - 25]]
            joints = [([x + 25, y - 3], "copper", [x + 25, y - 2], "ink")]
        # Reserve the subject's design envelope before freezing the moon. This accounts for
        # the locomotive's smoke, the dish receiver, and the airship's trailing fins.
        mirror = bool(rng.getrandbits(1))
        landscape_seed = rng.getrandbits(32)
        foreground_axis = rng.randint(w // 5, w // 2)
        proposed_moon = rng.randint(w // 7, w // 4)
        left, top, right, bottom = {
            "viaduct": (-32, -24, 16, -1),
            "observatory": (-18, -36, 16, -1),
            "harbor": (-29, -36, 25, -3),
        }[kind]
        mx, my = proposed_moon, h // 4 - 6
        dx = max(x + left - mx, 0, mx - (x + right))
        dy = max(y + top - my, 0, my - (y + bottom))
        moon_x = mx if dx * dx + dy * dy >= 81 else w - 10
        color = dict(zip(ROLES, ["#" + item + "ff" for item in PALETTES[theme].split()]))
        plans.append(
            {
                "kind": kind,
                "coordinate_space": "authored logical cells before optional horizontal mirror",
                "size": [w, h],
                "scale": scale,
                "theme": theme,
                "palette": color,
                "focus": [x, y],
                "mirror": mirror,
                "landscape_seed": landscape_seed,
                "foreground_axis": foreground_axis,
                "moon_x": moon_x,
                "initial_sky_layout_proposal_x": proposed_moon,
                "star_count": rng.randint(16, 32),
                "signature": light,
                "joints": [list(pair) for pair in joints],
                "min_subject_visible": 0.90,
                "min_exposed_cells_per_layer": 12,
                "min_foreground_overlap": 10,
                "min_moon_center_distance": 9,
            }
        )
    return plans


def sky(canvas, p, rng):
    w, h = p["size"]
    canvas.rect("sky", (0, 0, w - 1, h - 1))
    y = h // 4
    canvas.rect("haze", (0, y + 7, w, h))
    canvas.polygon(
        "haze",
        [
            (0, y + 3),
            (w // 5, y + 4),
            (w // 4, y + 7),
            (w // 2, y + 6),
            (w // 2 + 4, y + 4),
            (3 * w // 4, y + 2),
            (w, y + 3),
            (w, y + 9),
            (0, y + 9),
        ],
    )
    for _ in range(p["star_count"]):
        x, sy = rng.randrange(w), rng.randrange(2, y + 2)
        canvas.dot(rng.choice(["cloud", "haze", "moon"]), x, sy)
    mx, my = p["moon_x"], y - 6
    canvas.oval("moon", (mx - 7, my - 7, mx + 7, my + 7))
    canvas.line("cloud", [(mx - 6, my + 3), (mx, my + 3)])
    canvas.line("cloud", [(mx + 1, my - 3), (mx + 4, my - 3)])
    for i in range(6):
        cx, cy = rng.randrange(w), rng.randint(y - 1, y + 11)
        L = rng.randint(7, 18)
        canvas.polygon(
            "cloud",
            [
                (cx - L, cy),
                (cx - 4, cy - 1),
                (cx - 2, cy - 3),
                (cx + 3, cy - 3),
                (cx + 6, cy - 1),
                (cx + L, cy),
                (cx + L - 4, cy + 1),
                (cx - L + 3, cy + 1),
            ],
        )
        canvas.line("haze", [(cx - 5, cy + 1), (cx + 3, cy + 1)])


def tree(canvas, x, bottom, height, color, tip):
    top = bottom - height
    canvas.line(color, [(x, top), (x, bottom)], 2)
    for level, spread in [(0.15, 0.09), (0.30, 0.14), (0.47, 0.20), (0.65, 0.24), (0.83, 0.29)]:
        y = top + int(height * level)
        r = max(1, int(height * spread))
        canvas.polygon(color, [(x, y - max(3, r)), (x + r, y + 2), (x + 1, y + 1), (x - r, y + 2)])
        if r > 2:
            canvas.line(tip, [(x - 1, y - r + 2), (x - r + 1, y + 1)])


def terrain(canvas, p, rng):
    w, h = p["size"]
    for base, span, main, face, foot in [
        (h // 3, 10, "rock", "edge", "shadow"),
        (h // 2, 13, "shadow", "rock", "deep"),
    ]:
        peaks = [(-18, base)]
        while peaks[-1][0] < w + 15:
            px, _ = peaks[-1]
            peaks.append((px + rng.randrange(17, 31), base + rng.randint(-span, span)))
        bottom = min(h - 1, base + span + 12)
        canvas.polygon(main, peaks + [(w + 30, bottom), (-20, bottom)])
        for (x, y), (nx, ny) in itertools.pairwise(peaks):
            if ny <= y:
                continue
            canvas.polygon(
                face, [(x, y), (nx, ny), (nx - 7, ny + 3), (x + 10, y + 5), (x + 7, y + 6), (x + 3, y + 2)]
            )
            canvas.line(foot, [(x + 6, y + 12), (x + 10, y + 14), (x + 14, y + 14)])
    shore = 2 * h // 3
    canvas.polygon(
        "teal", [(0, shore + 1), (w // 3, shore - 2), (w // 2, shore + 1), (w, shore - 1), (w, h), (0, h)]
    )
    for _ in range(w // 2):
        rx, ry = rng.randrange(w), rng.randrange(shore + 2, h)
        canvas.line(rng.choice(["pine", "edge"]), [(rx, ry), (rx + rng.randint(1, 7), ry)])
    # The moon breaks into separate horizontal reflections between the nearer islands.
    for row in range(shore + 4, h - 2, 3):
        rx = p["moon_x"] + rng.randint(-3, 3)
        width = 1 + (row - shore) // 7
        canvas.line("edge", [(rx - width, row), (rx + width, row)])
    if p["kind"] == "harbor":
        for bx, by in ((w * 4 // 5, shore + 2), (w // 5, shore + 8)):
            canvas.line("deep", [(bx - 4, by), (bx + 3, by)])
            canvas.polygon("cloud", [(bx - 2, by - 2), (bx + 1, by - 7), (bx + 1, by - 2)])
    for edge in (0, w - 1):
        for _ in range(9):
            tx = edge + (1 if edge == 0 else -1) * rng.randint(0, w // 4)
            ty = shore + rng.randint(-2, 5)
            tree(canvas, tx, ty, rng.randint(4, 10), "deep", "rock")


def cliff(canvas, x, y, width, height, rng):
    canvas.polygon(
        "deep",
        [
            (x, y),
            (x + width, y),
            (x + width - 3, y + height // 3),
            (x + width - 6, y + height // 3 + 1),
            (x + width - 5, y + height - 3),
            (x + width // 2, y + height),
            (x + 3, y + height),
            (x, y + height // 2),
        ],
    )
    canvas.polygon(
        "rock",
        [
            (x, y),
            (x + width, y),
            (x + width - 4, y + 3),
            (x + 12, y + 4),
            (x + 8, y + 8),
            (x + 5, y + 7),
            (x + 2, y + 12),
        ],
    )
    for _ in range(width // 3):
        xx, yy = x + rng.randrange(3, max(4, width - 5)), y + rng.randint(4, max(5, height - 4))
        canvas.line("shadow", [(xx, yy), (xx + 1, yy - 2), (xx + 4, yy - 3)])


def architecture(canvas, p, rng):
    w, h = p["size"]
    x, y = p["focus"]
    kind = p["kind"]
    if kind == "viaduct":
        # Masonry piers and voussoirs leave open arches through to the water.
        for pier in range(x - 96, w + 25, 20):
            canvas.rect("shadow", (pier, y + 3, pier + 4, h))
            canvas.rect("rock", (pier, y + 4, pier + 1, h))
            canvas.polygon(
                "rock",
                [
                    (pier, y + 4),
                    (pier + 23, y + 4),
                    (pier + 23, y + 15),
                    (pier + 19, y + 14),
                    (pier + 17, y + 10),
                    (pier + 14, y + 8),
                    (pier + 10, y + 8),
                    (pier + 6, y + 10),
                    (pier + 4, y + 14),
                    (pier, y + 14),
                ],
            )
            canvas.line(
                "edge",
                [
                    (pier + 4, y + 13),
                    (pier + 7, y + 9),
                    (pier + 10, y + 7),
                    (pier + 14, y + 7),
                    (pier + 17, y + 9),
                    (pier + 19, y + 12),
                ],
            )
            for yy in range(y + 15, h, 5):
                canvas.line("rock", [(pier + 2, yy), (pier + 4, yy)])
        canvas.rect("deep", (0, y + 1, w, y + 3))
        canvas.line("brass", [(0, y), (w, y)])
        for xx in range(2, w, 5):
            canvas.line("rock", [(xx, y + 2), (xx + 1, y + 2)])
    elif kind == "observatory":
        cliff(canvas, x - 35, y + 12, 64, h - y - 10, rng)
        canvas.rect("shadow", (x - 19, y + 1, x + 16, y + 11))
        canvas.rect("rock", (x - 18, y + 2, x - 6, y + 10))
        canvas.rect("deep", (x + 13, y + 2, x + 16, y + 11))
        canvas.rect("brass", (x - 21, y, x + 18, y))
        for xx in range(x - 15, x + 12, 7):
            canvas.rect("ink", (xx, y + 4, xx + 3, y + 8))
            canvas.line("lamp", [(xx + 1, y + 5), (xx + 1, y + 7)])
        for side in (-1, 1):
            tx = x + side * 24
            canvas.line("deep", [(tx, y + 10), (tx, y - 8)])
            canvas.line("brass", [(tx - 3, y - 5), (tx + 3, y - 5)])
            canvas.dot("white", tx, y - 9)
        canvas.line("copper", [(x - 24, y - 4), (x - 12, y + 2)])
    else:
        canvas.rect("deep", (0, y + 1, w, y + 4))
        canvas.rect("brass", (0, y, w, y))
        for xx in range(-4, w, 13):
            canvas.rect("shadow", (xx, y + 4, xx + 2, h))
            canvas.line("deep", [(xx + 2, y + 12), (xx + 11, y + 4)], 2)
            canvas.dot("edge", xx + 1, y + 6)
        canvas.rect("ink", (x + 24, y - 2, x + 26, y - 1))
        canvas.rect("copper", (x - 28, y - 5, x - 23, y - 1))
        canvas.rect("brass", (x - 27, y - 9, x - 21, y - 6))
        canvas.line("deep", [(x - 27, y - 5), (x - 24, y - 2)])


def subject(canvas, p):
    x, y = p["focus"]
    if p["kind"] == "viaduct":
        # The coal tender, cab, boiler and headlamp read left-to-right.
        canvas.rect("ink", (x - 26, y - 8, x - 13, y - 4))
        canvas.rect("copper", (x - 25, y - 7, x - 14, y - 5))
        canvas.polygon("deep", [(x - 25, y - 9), (x - 22, y - 11), (x - 18, y - 10), (x - 14, y - 9)])
        canvas.line("brass", [(x - 12, y - 4), (x + 11, y - 4)])
        canvas.rect("ink", (x - 11, y - 15, x - 2, y - 5))
        canvas.rect("copper", (x - 10, y - 14, x - 3, y - 6))
        canvas.rect("deep", (x - 12, y - 16, x - 2, y - 15))
        canvas.rect("moon", (x - 9, y - 13, x - 7, y - 10))
        canvas.rect("lamp", (x - 5, y - 13, x - 4, y - 10))
        canvas.rect("deep", (x - 2, y - 10, x + 10, y - 5))
        canvas.line("teal", [(x - 1, y - 10), (x + 9, y - 10)])
        for xx in (x + 1, x + 8):
            canvas.line("brass", [(xx, y - 9), (xx, y - 6)])
        canvas.rect("ink", (x + 5, y - 15, x + 7, y - 10))
        canvas.rect("brass", (x + 4, y - 16, x + 8, y - 15))
        for i, (ox, oy, sw) in enumerate(
            [(2, 17, 3), (-4, 19, 5), (-10, 20, 6), (-17, 21, 7), (-25, 21, 7)]
        ):
            canvas.oval("cloud" if i % 2 else "edge", (x + ox - sw, y - oy - 2, x + ox + sw, y - oy + 1))
        canvas.polygon(
            "ink", [(x + 10, y - 8), (x + 14, y - 7), (x + 12, y - 5), (x + 16, y - 3), (x + 10, y - 3)]
        )
        canvas.line("white", [(x + 13, y - 7), (x + 14, y - 7)])
        for xx in (x - 23, x - 16, x - 7, x - 1, x + 5):
            canvas.oval("ink", (xx - 2, y - 5, xx + 2, y - 1))
            canvas.dot("brass", xx, y - 3)
        canvas.line("copper", [(x - 7, y - 3), (x + 5, y - 3)])
        canvas.line("edge", [(x - 25, y - 5), (x - 16, y - 5)])
        canvas.line("rock", [(x - 24, y - 9), (x - 20, y - 10)])
        canvas.line("brass", [(x - 11, y - 7), (x - 4, y - 7)])
        canvas.line("edge", [(x - 11, y - 15), (x - 3, y - 15)])
        canvas.line("copper", [(x + 11, y - 5), (x + 15, y - 3)])
        canvas.dot("lamp", x + 6, y - 13)
    elif p["kind"] == "observatory":
        canvas.polygon("ink", [(x - 5, y - 1), (x - 1, y - 13), (x + 3, y - 13), (x + 6, y - 1)])
        canvas.line("copper", [(x - 3, y - 2), (x + 1, y - 11)])
        canvas.rect("ink", (x - 6, y - 2, x + 6, y - 1))
        canvas.rect("brass", (x - 5, y - 3, x + 5, y - 3))
        canvas.polygon(
            "ink",
            [
                (x - 18, y - 22),
                (x - 10, y - 13),
                (x - 4, y - 10),
                (x + 1, y - 10),
                (x + 7, y - 13),
                (x + 12, y - 18),
                (x + 16, y - 29),
                (x + 13, y - 29),
            ],
        )
        canvas.polygon(
            "teal",
            [
                (x - 16, y - 22),
                (x - 8, y - 15),
                (x - 1, y - 12),
                (x + 4, y - 13),
                (x + 10, y - 18),
                (x + 14, y - 27),
            ],
        )
        canvas.line("moon", [(x - 17, y - 23), (x - 7, y - 22), (x + 2, y - 24), (x + 14, y - 29)])
        for ax, ay in ((-13, -22), (-6, -22), (6, -25), (13, -28)):
            canvas.line("edge", [(x + ax, y + ay), (x, y - 13)])
        canvas.line("brass", [(x - 15, y - 23), (x - 5, y - 35), (x + 13, y - 29)])
        canvas.rect("white", (x - 6, y - 36, x - 4, y - 35))
        canvas.line("white", [(x + 9, y - 22), (x + 10, y - 22)])
        canvas.line("brass", [(x + 1, y - 11), (x + 1, y - 7)])
        canvas.dot("lamp", x + 2, y - 12)
        canvas.dot("rock", x - 4, y - 2)
    else:
        # Ribbed envelope, insignia, rigging, cabin, mooring line.
        canvas.polygon(
            "copper",
            [(x - 17, y - 26), (x - 28, y - 35), (x - 25, y - 24), (x - 29, y - 19), (x - 17, y - 19)],
        )
        canvas.line("brass", [(x - 26, y - 32), (x - 22, y - 24)])
        canvas.oval("ink", (x - 21, y - 36, x + 23, y - 16))
        canvas.oval("copper", (x - 20, y - 35, x + 22, y - 18))
        canvas.oval("brass", (x - 18, y - 35, x + 19, y - 25))
        canvas.line("lamp", [(x - 12, y - 32), (x - 8, y - 33), (x + 3, y - 33)])
        canvas.line("brass", [(x - 12, y - 20), (x - 8, y - 19), (x + 7, y - 19), (x + 14, y - 21)])
        canvas.line("deep", [(x - 16, y - 24), (x + 19, y - 24)])
        for ofs in (-12, -5, 4, 12):
            canvas.line(
                "deep",
                [
                    (x + ofs, y - 34),
                    (x + ofs + 3, y - 30),
                    (x + ofs + 4, y - 25),
                    (x + ofs + 3, y - 20),
                    (x + ofs + 1, y - 18),
                ],
            )
        canvas.polygon("ink", [(x - 1, y - 31), (x + 4, y - 26), (x, y - 21), (x - 5, y - 26)])
        canvas.line("lamp", [(x - 1, y - 28), (x - 1, y - 24)])
        canvas.line("white", [(x - 2, y - 25), (x, y - 25)])
        canvas.dot("brass", x + 18, y - 26)
        for xx in (-13, -6, 12):
            canvas.line("ink", [(x + xx, y - 18), (x + xx // 2, y - 10)])
        canvas.polygon("ink", [(x - 10, y - 11), (x + 11, y - 11), (x + 7, y - 6), (x - 6, y - 6)])
        canvas.line("brass", [(x - 8, y - 10), (x + 8, y - 10)])
        canvas.line("copper", [(x - 6, y - 7), (x + 6, y - 7)])
        canvas.line("rock", [(x - 12, y - 8), (x - 12, y - 13)])
        canvas.line("deep", [(x - 12, y - 10), (x - 8, y - 10)])
        for xx in (-5, -1, 3):
            canvas.dot("lamp", x + xx, y - 9)
        canvas.line("copper", [(x + 9, y - 9), (x + 16, y - 5), (x + 25, y - 3)])


def foreground(canvas, p, axis):
    w, h = p["size"]
    if p["kind"] == "harbor":
        canvas.polygon("ink", [(axis - 7, h), (axis - 2, h // 3), (axis + 1, h // 3), (axis, h)])
        canvas.line("shadow", [(axis - 5, h - 1), (axis - 1, h // 3 + 2)])
        canvas.line("deep", [(axis - 1, h // 3 + 4), (axis + 18, h // 3 - 5)], 3)
        canvas.line("brass", [(axis - 1, h // 3 + 2), (axis + 17, h // 3 - 6)])
        canvas.line("ink", [(axis + 16, h // 3 - 4), (axis + 16, h * 2 // 3 - 7)])
        canvas.rect("copper", (axis + 15, h * 2 // 3 - 7, axis + 17, h * 2 // 3 - 5))
    else:
        tree(canvas, axis, h + 3, h * 4 // 5, "ink", "pine")
        tree(canvas, axis - 10, h + 4, h // 2, "deep", "pine")
    canvas.polygon(
        "ink",
        [
            (0, h - 7),
            (8, h - 9),
            (w // 4, h - 4),
            (w // 2, h - 2),
            (w * 3 // 4, h - 3),
            (w - 16, h - 7),
            (w, h - 11),
            (w, h),
            (0, h),
        ],
    )
    for x in range(w - 14, w + 2, 4):
        canvas.line("pine", [(x, h - 7), (x - 3, h - 13 - (x % 5))])


def measure(directory, plan, manifest):
    """Check delivered colors at planned landmarks and ownership of overlapping layers."""
    w, h = plan["size"]
    with Image.open(directory / "audit" / "native.png") as opened:
        final = np.array(opened.convert("RGBA"))
    if plan["mirror"]:
        final = final[:, ::-1]
    coverage = []
    layers = []
    for item in manifest["layers"]:
        with Image.open(directory / item["image"]) as opened:
            sample = np.array(opened.convert("RGBA"))[:: plan["scale"], :: plan["scale"]]
        if plan["mirror"]:
            sample = sample[:, ::-1]
        layers.append(sample)
        coverage.append((sample[:, :, 3] == 255) & item.get("visible", True))
    checks = {}
    white = bytes.fromhex(plan["palette"]["white"][1:])
    checks["signature"] = all(bytes(final[y, x]) == white for x, y in plan["signature"])
    checks["contact"] = all(
        bytes(final[ay, ax]) == bytes.fromhex(plan["palette"][a][1:])
        and bytes(final[by, bx]) == bytes.fromhex(plan["palette"][b][1:])
        for (ax, ay), a, (bx, by), b in plan["joints"]
    )
    exposed = {}
    obscured = np.zeros((h, w), bool)
    for entry, mask, paint in reversed(list(zip(manifest["layers"], coverage, layers))):
        seen = mask & ~obscured & (paint == final).all(axis=2)
        exposed[entry["id"]] = int(seen.sum())
        obscured |= mask
    subject_total = int((layers[3][:, :, 3] == 255).sum())
    fraction = exposed["subject"] / max(1, subject_total)
    checks["subject_readability"] = fraction >= plan["min_subject_visible"]
    checks["depth_planes"] = min(exposed.values()) >= plan["min_exposed_cells_per_layer"]
    overlap = int((coverage[-1] & (coverage[2] | coverage[3])).sum())
    checks["foreground_crosses_structure"] = overlap >= plan["min_foreground_overlap"]
    # A radius-seven moon touching a silhouetted mast or conifer reads as a single object.
    yy, xx = np.nonzero(coverage[-1])
    squared = (xx - plan["moon_x"]) ** 2 + (yy - (h // 4 - 6)) ** 2
    nearest = float(squared.min()) ** 0.5 if len(squared) else None
    checks["moon_foreground_clearance"] = (
        nearest is not None and nearest >= plan["min_moon_center_distance"]
    )
    sy, sx = np.nonzero(coverage[3])
    subject_squared = (sx - plan["moon_x"]) ** 2 + (sy - (h // 4 - 6)) ** 2
    subject_distance = float(subject_squared.min()) ** 0.5 if len(subject_squared) else None
    checks["moon_subject_clearance"] = (
        subject_distance is None or subject_distance >= plan["min_moon_center_distance"]
    )
    return {
        "nearest_subject_to_moon_center": round(subject_distance, 3)
        if subject_distance is not None
        else None,
        "nearest_foreground_to_moon_center": round(nearest, 3) if nearest is not None else None,
        "checks": checks,
        "subject_visible_fraction": round(fraction, 5),
        "exposed_cells": exposed,
        "foreground_structure_overlap": overlap,
        "status": "pass" if all(checks.values()) else "fail",
    }


def attempt(case_dir, label, p, axis, *, control=None):
    directory = case_dir / label
    directory.mkdir()
    palette = p["palette"]
    w, h = p["size"]
    scale = p["scale"]
    profile = {
        "schema_version": 1,
        "logical_size": f"{w}x{h}",
        "scale": scale,
        "alpha": "opaque",
        "max_colors": len(palette),
        "allowed_palette": ["#00000000", *palette.values()],
        "transparent_rgb": "exact",
    }
    write(directory / "profile.json", profile)
    manifest = {"schema_version": 1, "name": p["kind"], "profile": "profile.json", "layers": []}
    rng = random.Random(p["landscape_seed"])
    for name, paint in (
        ("sky", lambda c: sky(c, p, rng)),
        ("terrain", lambda c: terrain(c, p, rng)),
        ("architecture", lambda c: architecture(c, p, rng)),
        ("subject", lambda c: subject(c, p)),
        ("foreground", lambda c: foreground(c, p, axis)),
    ):
        canvas = Ink((w, h), palette)
        paint(canvas)
        if control == "broken_contact" and name == "subject":
            (ax, ay), _, _, _ = p["joints"][0]
            canvas.draw.point((ax, ay), fill=(0, 0, 0, 0))
        artwork = canvas.image
        if p["mirror"]:
            artwork = artwork.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        file = directory / (name + ".png")
        artwork.resize((w * scale, h * scale), Image.Resampling.NEAREST).save(file)
        manifest["layers"].append(
            {
                "id": name,
                "image": file.name,
                "logical_size": f"{w}x{h}",
                "position": [0, 0],
                "sha256": digest(file),
                "visible": not (control == "hidden_subject" and name == "subject"),
            }
        )
    write(directory / "manifest.json", manifest)
    audits = pixel_layers.compose(directory / "manifest.json", directory / "audit")
    technical = audits["status"]
    composition = (
        measure(directory, p, manifest) if technical == "pass" else {"status": "not_run", "checks": {}}
    )
    result = {
        "status": "pass" if technical == composition["status"] == "pass" else "fail",
        "technical_status": technical,
        "composition": composition,
        "foreground_axis": axis,
        "brief_sha256": digest(case_dir / "brief.json"),
        "manifest": str(Path(label) / "manifest.json"),
        "audit": str(Path(label) / "audit/layers.json"),
    }
    if technical == "pass":
        for key, file in (
            ("native", "native.png"),
            ("rendered", "rendered.png"),
            ("overlay", "final/grid_overlay.png"),
        ):
            result[key] = str(Path(label) / "audit" / file)
    write(directory / "result.json", result)
    return result


REVIEW_FILE = Path(__file__).resolve().parents[1] / "docs/examples/quality-study/scene-reviews.json"


def reviewed_artwork(kind, native):
    with Image.open(native) as image:
        size = list(image.size)
        rgba_digest = hashlib.sha256(image.convert("RGBA").tobytes()).hexdigest()
    registry = json.loads(REVIEW_FILE.read_text(encoding="utf-8"))
    for review in registry["reviews"]:
        if (review["kind"], review["size"], review["native_rgba_sha256"]) == (kind, size, rgba_digest):
            return dict(review, reviewer=registry["reviewer"])
    return {"kind": kind, "status": "not_reviewed", "size": size, "native_rgba_sha256": rgba_digest}


def run(out_dir: Path, seed: int):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"Scene study needs an empty output directory: {out}")
    plans = plan_cases(seed)
    write(out / "plans.json", {"seed": seed, "plans": plans})
    sequence = 0

    def record(stage, **evidence):
        nonlocal sequence
        sequence += 1
        with (out / "events.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    dict(
                        step=sequence,
                        utc=datetime.now(UTC).isoformat(timespec="milliseconds"),
                        stage=stage,
                        **evidence,
                    ),
                    allow_nan=False,
                )
                + "\n"
            )

    record("plans_frozen", path="plans.json", sha256=digest(out / "plans.json"))
    cases = []
    for p in plans:
        case_dir = out / p["kind"]
        case_dir.mkdir()
        write(case_dir / "brief.json", p)
        revisions = []
        attempts = []
        record(
            "brief_frozen",
            case=p["kind"],
            path=f"{p['kind']}/brief.json",
            sha256=digest(case_dir / "brief.json"),
        )
        axis = p["foreground_axis"]
        for step in range(3):
            label = f"attempt-{step + 1}"
            record("generate", case=p["kind"], attempt=label, foreground_axis=axis)
            result = attempt(case_dir, label, p, axis)
            record(
                "candidate_checked",
                case=p["kind"],
                attempt=label,
                status=result["status"],
                path=f"{p['kind']}/{label}/result.json",
                sha256=digest(case_dir / label / "result.json"),
            )
            attempts.append(result)
            if result["status"] == "pass":
                break
            failed = [k for k, v in result["composition"]["checks"].items() if not v]
            if result["technical_status"] != "pass" or not failed:
                break
            # The only editable composition parameter is foreground placement.
            # Preserve every actor, its registered anchors, palette and seed.
            if failed == ["moon_foreground_clearance"]:
                next_axis = p["moon_x"] - 13 if step == 0 else p["size"][0] - 4
                diagnosis = "The foreground silhouette touches the moon's two-cell clearance margin."
            elif failed == ["foreground_crosses_structure"]:
                next_axis = max(3, p["focus"][0] - 32)
                diagnosis = "The foreground misses the structure; their opaque masks share too few cells."
            else:
                next_axis = 3 if step == 0 else p["size"][0] - 4
                diagnosis = (
                    "The foreground overlaps the subject's locked features or required visible area."
                )
            if next_axis == axis or step == 2:
                break
            revision = f"revision-{step + 1}.json"
            revisions.append(revision)
            write(
                case_dir / revision,
                {
                    "failed_checks": failed,
                    "diagnosis": diagnosis,
                    "change": {"foreground_axis": [axis, next_axis]},
                    "brief_sha256": digest(case_dir / "brief.json"),
                },
            )
            record(
                "failure_diagnosed",
                case=p["kind"],
                attempt=label,
                path=f"{p['kind']}/{revision}",
                failed_checks=failed,
            )
            axis = next_axis
        # This counterexample deliberately removes the focal subject while preserving a valid grid.
        control = attempt(case_dir, "control-hidden-subject", p, axis, control="hidden_subject")
        rejected = (
            control["technical_status"] == "pass"
            and control["composition"]["status"] == "fail"
            and not control["composition"]["checks"]["signature"]
            and not control["composition"]["checks"]["subject_readability"]
        )
        broken = attempt(case_dir, "control-broken-contact", p, axis, control="broken_contact")
        contact_rejected = (
            broken["technical_status"] == "pass"
            and broken["composition"]["status"] == "fail"
            and not broken["composition"]["checks"]["contact"]
            and broken["composition"]["checks"]["signature"]
        )
        for control_name, expected in (
            ("control-hidden-subject", rejected),
            ("control-broken-contact", contact_rejected),
        ):
            record(
                "negative_control_checked",
                case=p["kind"],
                control=control_name,
                rejected_as_expected=expected,
                path=f"{p['kind']}/{control_name}/result.json",
            )
        last = attempts[-1]
        review = (
            reviewed_artwork(p["kind"], case_dir / last["native"])
            if last["status"] == "pass"
            else {"status": "changes_needed"}
        )
        write(case_dir / "visual-review.json", review)
        record(
            "art_review_recorded",
            case=p["kind"],
            status=review["status"],
            path=f"{p['kind']}/visual-review.json",
        )
        cases.append(
            {
                "kind": p["kind"],
                "status": "pass" if last["status"] == "pass" and rejected and contact_rejected else "fail",
                "brief": p["kind"] + "/brief.json",
                "artifact_base": p["kind"],
                "attempts": attempts,
                "revisions": revisions,
                "controls": [
                    {
                        "kind": "injected_hidden_subject",
                        "rejected_as_expected": rejected,
                        "result": control,
                    },
                    {
                        "kind": "injected_broken_contact",
                        "rejected_as_expected": contact_rejected,
                        "result": broken,
                    },
                ],
                "artistic_status": review["status"],
                "artistic_review": f"{p['kind']}/visual-review.json",
            }
        )
    summary = {
        "seed": seed,
        "status": "pass" if all(c["status"] == "pass" for c in cases) else "fail",
        "cases": cases,
    }
    write(out / "scenes.json", summary)
    record(
        "suite_finished", status=summary["status"], path="scenes.json", sha256=digest(out / "scenes.json")
    )
    return summary


def verify(out_dir: Path):
    """Reopen the original layers and exports, rebuild the canvas, and recompute every gate."""
    out = Path(out_dir)
    findings = []
    checked = 0

    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))

    def check(condition, message):
        if not condition:
            findings.append(message)

    def decoded(path, p, enlarged=True):
        w, h = p["size"]
        scale = p["scale"] if enlarged else 1
        with Image.open(path) as image:
            if image.format != "PNG" or image.n_frames != 1 or image.size != (w * scale, h * scale):
                raise ValueError(f"{path.name}: expected one PNG of {w * scale} by {h * scale}")
            rgba = np.asarray(image.convert("RGBA"))
        native = rgba[::scale, ::scale]
        check(
            np.all(rgba.reshape(h, scale, w, scale, 4) == native[:, None, :, None, :]),
            f"{path}: nonuniform cell",
        )
        allowed = {bytes.fromhex(hexcode[1:]) for hexcode in p["palette"].values()} | {bytes(4)}
        actual = {bytes(row) for row in np.unique(native.reshape(-1, 4), axis=0)}
        check(actual <= allowed, f"{path}: undeclared RGBA entry")
        return native

    try:
        summary = read(out / "scenes.json")
        frozen = read(out / "plans.json")
        plans = plan_cases(summary["seed"])
        check(frozen == {"seed": summary["seed"], "plans": plans}, "Seed and frozen scene plans differ")
        check([case["kind"] for case in summary["cases"]] == list(KINDS), "Scene list differs")
        expected_events = [("plans_frozen", None)]
        for p, case in zip(plans, summary["cases"], strict=True):
            kind = p["kind"]
            root = out / kind
            check(read(root / "brief.json") == p, f"{kind}: frozen brief differs")
            expected_events.append(("brief_frozen", kind))
            n = len(case["attempts"])
            check(1 <= n <= 3 and len(case["revisions"]) == n - 1, f"{kind}: invalid attempt count")
            labels = [f"attempt-{i + 1}" for i in range(n)] + [
                "control-hidden-subject",
                "control-broken-contact",
            ]
            check(
                [c["kind"] for c in case["controls"]]
                == ["injected_hidden_subject", "injected_broken_contact"],
                f"{kind}: missing negative control",
            )
            records = case["attempts"] + [control["result"] for control in case["controls"]]
            previous_axis = p["foreground_axis"]
            for i, (label, item) in enumerate(zip(labels, records, strict=True)):
                directory = root / label
                audit = directory / "audit"
                manifest = read(directory / "manifest.json")
                audit_log = read(audit / "layers.json")
                check(
                    read(directory / "result.json") == item
                    and item["brief_sha256"] == digest(root / "brief.json"),
                    f"{kind}/{label}: stale result or brief",
                )
                check(
                    [entry["id"] for entry in manifest["layers"]]
                    == ["sky", "terrain", "architecture", "subject", "foreground"],
                    f"{kind}/{label}: wrong layer order",
                )
                check(
                    audit_log["manifest"]["sha256"] == digest(directory / "manifest.json")
                    and audit_log["input_integrity"]["profile"]["sha256_after"]
                    == digest(directory / "profile.json"),
                    f"{kind}/{label}: manifest or profile digest mismatch",
                )
                w, h = p["size"]
                composed = np.zeros((h, w, 4), np.uint8)
                for j, (entry, logged) in enumerate(
                    zip(manifest["layers"], audit_log["results"], strict=True)
                ):
                    name = entry["id"]
                    src = directory / (name + ".png")
                    visible = not (label == "control-hidden-subject" and name == "subject")
                    check(
                        entry["image"] == src.name
                        and entry["position"] == [0, 0]
                        and entry["logical_size"] == f"{w}x{h}"
                        and entry["visible"] == visible,
                        f"{kind}/{label}: invalid placement of {name}",
                    )
                    check(
                        entry["sha256"] == logged["source_sha256"] == digest(src)
                        and logged["status"] == "pass"
                        and logged["report_sha256"]
                        == digest(audit / "layers" / f"{j:04d}" / "qa" / "report.json"),
                        f"{kind}/{label}: {name} audit or source digest mismatch",
                    )
                    cells = decoded(src, p)
                    if visible:
                        opaque = cells[:, :, 3] == 255
                        composed[opaque] = cells[opaque]
                for name, enlarged in (("native", False), ("rendered", True)):
                    file = audit / (name + ".png")
                    check(
                        digest(file) == audit_log["final"]["artifacts"][name]["sha256"]
                        and np.array_equal(decoded(file, p, enlarged), composed),
                        f"{kind}/{label}: {name} differs from layers",
                    )
                check(
                    (composed[:, :, 3] == 255).all()
                    and audit_log["final"]["report_sha256"] == digest(audit / "final/report.json")
                    and item["technical_status"] == audit_log["status"] == "pass",
                    f"{kind}/{label}: final audit mismatch",
                )
                measured = measure(directory, p, manifest)
                check(
                    item["composition"] == measured and item["status"] == measured["status"],
                    f"{kind}/{label}: stored composition differs from PNGs",
                )
                if i < n:
                    expected_events.extend([("generate", kind), ("candidate_checked", kind)])
                    check(
                        item["foreground_axis"] == previous_axis, f"{kind}/{label}: revision axis differs"
                    )
                    if i < n - 1:
                        rev = read(root / f"revision-{i + 1}.json")
                        failures = [k for k, v in measured["checks"].items() if not v]
                        check(
                            bool(failures)
                            and failures == rev["failed_checks"]
                            and rev["change"]["foreground_axis"][0] == previous_axis
                            and rev["diagnosis"]
                            and rev["brief_sha256"] == digest(root / "brief.json"),
                            f"{kind}/{label}: unsubstantiated revision",
                        )
                        previous_axis = rev["change"]["foreground_axis"][1]
                        expected_events.append(("failure_diagnosed", kind))
                    else:
                        check(measured["status"] == "pass", f"{kind}: final composition failed")
                else:
                    expected_events.append(("negative_control_checked", kind))
                    gate = "signature" if i == n else "contact"
                    check(
                        measured["status"] == "fail"
                        and not measured["checks"][gate]
                        and case["controls"][i - n]["rejected_as_expected"],
                        f"{kind}/{label}: negative control accepted",
                    )
                checked += 1
            last = case["attempts"][-1]
            visual = reviewed_artwork(kind, root / last["native"])
            check(
                read(root / "visual-review.json") == visual and case["artistic_status"] == visual["status"],
                f"{kind}: visual review does not identify these native pixels",
            )
            check(case["status"] == "pass", f"{kind}: unresolved scene")
            expected_events.append(("art_review_recorded", kind))
        expected_events.append(("suite_finished", None))
        rows = [
            json.loads(line) for line in (out / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        check(
            [(r["stage"], r.get("case")) for r in rows] == expected_events,
            "Missing or out-of-order scene stages",
        )
        times = []
        for number, row in enumerate(rows, 1):
            check(row["step"] == number, "Scene event numbering differs")
            stamp = datetime.fromisoformat(row["utc"])
            check(stamp.utcoffset() == UTC.utcoffset(stamp), "Scene timestamp must be UTC")
            times.append(stamp)
            if "sha256" in row:
                target = (out / row["path"]).resolve()
                check(
                    target.is_relative_to(out.resolve()) and digest(target) == row["sha256"],
                    "Scene event digest mismatch",
                )
        check(times == sorted(times), "Scene timestamps are out of order")
        check(summary["status"] == "pass", "Unresolved scene suite")
    except (OSError, KeyError, IndexError, ValueError, TypeError) as exc:
        findings.append(f"Could not verify scene evidence: {exc}")
    return {
        "status": "fail" if findings else "pass",
        "attempts_and_controls_checked": checked,
        "findings": findings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    results = run(args.out_dir, args.seed)
    print(f"{results['status']} — {args.out_dir / 'scenes.json'}")
    raise SystemExit(0 if results["status"] == "pass" else 2)
