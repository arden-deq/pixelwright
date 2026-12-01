# SPDX-License-Identifier: Apache-2.0
"""Native-cell floor shadows and three-frame contact accents for the boxing ring."""
from __future__ import annotations

from math import floor

from PIL import Image, ImageDraw

SIZE = (256, 144)
SHADOW_RIM = "#536d81"
SHADOW_MID = "#475f74"
SHADOW_CORE = "#374a60"
GOLD = "#e99a52"
AMBER = "#ffca69"
ICE = "#a1d9d6"
LIGHT = "#fff1c7"
PALETTE = (SHADOW_RIM, SHADOW_MID, SHADOW_CORE, GOLD, AMBER, ICE, LIGHT)


def _cell(v):
    return floor(v + 0.5)


def cast_shadows(arena: Image.Image, left_pose: dict, right_pose: dict) -> Image.Image:
    """Project both fighters on the mat, keeping a lifted boot's shadow on the floor."""
    if arena.size != SIZE:
        raise ValueError("Boxing shadows require a 256×144 native ring")
    result = arena.convert("RGBA")
    if result.getextrema()[3] != (255, 255):
        raise ValueError("Boxing shadows require an opaque ring background")
    draw = ImageDraw.Draw(result)
    for pose in (left_pose, right_pose):
        nx, ny = map(_cell, pose["near_foot"])
        fx, fy = map(_cell, pose["far_foot"])
        # Linked, stepped pools read as one figure's weight on a foreshortened mat.
        left, right = min(nx, fx), max(nx, fx)
        draw.polygon(
            [(left - 10, 128), (left - 5, 126), (right + 4, 126),
             (right + 11, 128), (right + 14, 130), (right + 11, 131),
             (right - 1, 132), (left, 132), (left - 8, 131), (left - 12, 129)],
            fill=SHADOW_RIM,
        )
        draw.polygon(
            [(left - 7, 128), (left - 3, 127), (right + 2, 127),
             (right + 9, 129), (right + 8, 130), (right - 1, 131),
             (left - 4, 130), (left - 8, 129)], fill=SHADOW_MID,
        )
        for x, sole_y, ground_y in ((fx, fy, 127), (nx, ny, 130)):
            lift = max(0, ground_y - sole_y)
            radius = max(2, 6 - lift)
            color = SHADOW_CORE if lift <= 1 else SHADOW_MID
            draw.polygon(
                [(x - radius, ground_y + 1), (x - radius + 2, ground_y),
                 (x + radius, ground_y), (x + radius + 2, ground_y + 1),
                 (x + radius, ground_y + 2), (x - radius + 1, ground_y + 2)],
                fill=color,
            )
    return result


# Local coordinates use positive x toward the opponent. The central cells
# remain free so the glove-to-guard/face contact can be seen on the artwork.
_RAYS = (
    (
        ((-2, -3), (-6, -10), (-3, -8), (0, -4)),
        ((2, -4), (5, -11), (5, -8), (3, -4)),
        ((-4, 0), (-12, -3), (-7, -3)),
        ((-3, 3), (-7, 7), (-5, 3)),
    ),
    (
        ((-5, -7), (-9, -14), (-7, -12)),
        ((4, -7), (7, -13), (7, -10)),
        ((-9, -1), (-14, -3), (-11, -3)),
        ((-6, 5), (-9, 8), (-8, 5)),
    ),
    (
        ((-10, -13), (-11, -15)),
        ((7, -12), (8, -14)),
        ((-13, -3), (-15, -4)),
    ),
)


def render_effects(i: int, frames: list) -> Image.Image:
    """Render sparse contact flashes anchored to the moving attacker's actual glove."""
    if not 0 <= i < len(frames):
        raise IndexError("Boxing effects frame index outside the exchange")
    layer = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(layer)
    for origin in range(max(0, i - 2), i + 1):
        age = i - origin
        for contact in frames[origin].get("contacts", ()):
            side = contact["attacker"]
            glove = contact["glove"]
            before = frames[origin][side][glove]
            now = frames[i][side][glove]
            # Flecks trail the recoiling glove, then disperse near the contact.
            # Following the hand at full speed carried old sparks across the eyes.
            cx, cy = (_cell(point + (b - a) * 0.4) for point, a, b in zip(contact["point"], before, now))
            direction = 1 if side == "left" else -1
            accent = AMBER if side == "left" else ICE
            for k, shape in enumerate(_RAYS[age]):
                points = [(cx + direction * x, cy + y) for x, y in shape]
                if age == 2:
                    draw.line(points, fill=accent)
                else:
                    draw.polygon(points, fill=accent if k < 2 else GOLD)
                    draw.line(points[:2], fill=LIGHT if age == 0 else accent)
    if layer.getbbox():
        for side in ("left", "right"):
            hx, hy = map(_cell, frames[i][side]["head"])
            draw.ellipse((hx - 10, hy - 12, hx + 10, hy + 10), fill=(0, 0, 0, 0))
    return layer
