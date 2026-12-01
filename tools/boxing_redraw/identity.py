# SPDX-License-Identifier: Apache-2.0
"""Pixel evidence for the costume colors of the registered boxing pair."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw


# Fractions of a side's visible head-to-sole height. Compare only foreground
# pixels within each band, since padding and stance width vary between poses.
PARTS = {
    "gloves": ((0.025, 0.46), ("red", "green"), (0.022, 0.025)),
    "trunks": ((0.43, 0.65), ("gold", "teal"), (0.024, 0.045)),
    "boots": ((0.845, 1.00), ("ivory", "dark"), (0.14, 0.18)),
}


def _inks(image):
    hsv = np.asarray(image.convert("RGB").convert("HSV")).astype(float) / 255.
    h, s, v = hsv.transpose(2, 0, 1)
    h = h * 360.
    return {
        # Saturated crimson highlights separate leather from warm brown skin shadows.
        "red": ((h <= 8) | (h >= 343)) & (s >= .54) & (v >= .40),
        "green": (h >= 88) & (h <= 186) & (s >= .19) & (v >= .24),
        "gold": (h >= 22) & (h <= 56) & (s >= .48) & (v >= .52),
        "teal": (h >= 130) & (h <= 205) & (s >= .20) & (v >= .21),
        "ivory": ((s < .10) | ((h >= 20) & (h <= 64))) & (s <= .46) & (v >= .59),
        "dark": (v >= .065) & (v <= .48) & ((s < .12) | ((h >= 192) & (h <= 270))),
    }


def _regions(opaque, side):
    y, x = np.indices(opaque.shape)
    side_mask = opaque & ((x < opaque.shape[1] // 2) if side == 0 else (x >= opaque.shape[1] // 2))
    # Require a two-pixel-wide occupied row so a detached single-cell speck cannot set the height.
    rows = np.flatnonzero(side_mask.sum(axis=1) >= 2)
    if len(rows) < 12:
        return {}
    height = rows[-1] - rows[0] + 1
    relative_y = (y - rows[0]) / max(1, height - 1)
    by_part = {part: side_mask & (relative_y >= bounds[0]) & (relative_y <= bounds[1])
               for part, (bounds, _, _) in PARTS.items()}
    # Keep the glove test on the inward-facing side of this fighter's torso.
    waist_x = x[by_part["trunks"]]
    if len(waist_x):
        center = np.median(waist_x)
        inward = x >= center - .12 * height if side == 0 else x <= center + .12 * height
        by_part["gloves"] &= inward
    # A straight can put almost the entire lead glove on the other side. Limit
    # the extended search to the upper inter-fighter corridor inside one reach.
    mid = opaque.shape[1] // 2
    across = (x >= mid) & (x <= mid + .34 * height) if side == 0 else (x < mid) & (x >= mid - .34 * height)
    lo, hi = PARTS["gloves"][0]
    # Across-center evidence must remain connected through the drawing to this
    # torso. In guard, the other fighter's isolated gloves cannot support a pass.
    reachable = np.zeros_like(opaque)
    wy, wx = np.nonzero(by_part["trunks"])
    if len(wx):
        anchor = int(np.argmin((wx - np.median(wx)) ** 2 + (wy - np.median(wy)) ** 2))
        connected = Image.fromarray(opaque.astype(np.uint8) * 255).copy()
        ImageDraw.floodfill(connected, (int(wx[anchor]), int(wy[anchor])), 128)
        reachable = np.asarray(connected) == 128
    by_part["crossover"] = reachable & across & (relative_y >= lo) & (relative_y <= hi)
    return by_part


def _largest_patch(mask):
    """Largest 4-connected patch; scattered opponent skin highlights cannot add up to a glove."""
    remaining = set(zip(*np.nonzero(mask)))
    largest = []
    while remaining:
        todo = [remaining.pop()]
        patch = []
        while todo:
            y, x = todo.pop()
            patch.append((y, x))
            for neighbor in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    todo.append(neighbor)
        if len(patch) > len(largest) or (len(patch) == len(largest) and min(patch) < min(largest)):
            largest = patch
    result = np.zeros_like(mask)
    if len(largest) >= 8:
        y, x = zip(*largest)
        result[y, x] = True
    return result


def identity_report(frames, names):
    """Assess a nonempty sequence of transparent 256×144 RGBA pair drawings with guard first.

    Returns a JSON-serializable status, feature measurements per frame and findings.
    A fail flags missing or reversed costume evidence; review flags a substantial loss
    of retained color relative to guard. Neither score establishes anatomical identity.
    """
    frames, names = list(frames), list(names)
    if not frames or len(frames) != len(names) or any(not isinstance(n, str) or not n for n in names):
        raise ValueError("Supply one nonempty label per projected frame, starting with the guard")
    results, findings, reference = [], [], {}
    for index, (image, name) in enumerate(zip(frames, names, strict=True)):
        if image.size != (256, 144) or image.mode != "RGBA":
            raise ValueError(f"{name}: expected a 256×144 native RGBA fighter pair")
        alpha = np.asarray(image.getchannel("A"))
        if np.any((alpha != 0) & (alpha != 255)) or np.all(alpha):
            raise ValueError(f"{name}: expected binary-alpha fighters on transparency")
        inks, features = _inks(image), {}
        for side, owner in enumerate(("left", "right")):
            regions = _regions(alpha != 0, side)
            for part, (_, colors, floors) in PARTS.items():
                key = f"{owner}_{part}"
                ink, other = colors[side], colors[1 - side]
                region = regions.get(part)
                if region is None:
                    region = np.zeros_like(alpha, dtype=bool)
                own_area = int(region.sum())
                own_hit = region & inks[ink]
                area = own_area
                hit = own_hit
                cross_count = 0
                if part == "gloves" and "crossover" in regions:
                    corridor = regions["crossover"]
                    extra = _largest_patch(corridor & inks[ink])
                    cross_count = int(extra.sum())
                    hit = own_hit | extra
                    area += int(corridor.sum())
                ys, xs = np.nonzero(hit)
                count = int(len(xs))
                competing = int((region & inks[other]).sum())
                fraction = count / max(1, area)
                # Contact can connect the opponent's whole torso to the corridor.
                # Its extra foreground must not dilute the moving fighter's score.
                support = count / max(1, own_area)
                if index == 0:
                    reference[key] = support
                retention = support / reference[key] if reference[key] > 0 else None
                flag = None
                if count < 5 or support < floors[side]:
                    flag = ("fail", "missing_color")
                elif competing / max(1, own_area) >= max(.07, floors[1 - side]) and competing > 1.7 * count:
                    flag = ("fail", "opposing_color_dominates")
                elif retention is not None and retention < .30:
                    flag = ("review", "reduced_color_coverage")
                status = flag[0] if flag else "pass"
                if flag:
                    findings.append({"index": index, "frame": name, "feature": key, "status": status, "code": flag[1]})
                features[key] = {"expected_color": ink, "other_costume_color": other,
                                 "region_pixels": area, "matched_pixels": count, "crossover_patch_pixels": cross_count,
                                 "own_side_region_pixels": own_area, "own_side_other_color_pixels": competing,
                                 "fraction": round(fraction, 4), "support_per_own_region": round(support, 4),
                                 "minimum_support_per_own_region": floors[side],
                                 "guard_fraction_ratio": None if retention is None else round(retention, 3),
                                 "matched_bbox_xyxy_inclusive": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
                                 if count else None, "status": status}
        statuses = {f["status"] for f in features.values()}
        state = "fail" if "fail" in statuses else "review" if "review" in statuses else "pass"
        results.append({"index": index, "name": name, "status": state, "features": features})
    states = {r["status"] for r in results}
    return {"schema_version": 1, "status": "fail" if "fail" in states else "review" if "review" in states else "pass",
            "reference": names[0], "frames": results, "findings": findings,
            "scope": "Visible costume-color evidence in left/right stage bands, with connected glove color across the centerline.",
            "limitations": ["A crossing hand or covered outfit part may require visual review.",
                            "Nearby skin, shadow and trim can share garment colors. Counts do not segment individual garments.",
                            "At contact the silhouettes can join, making glove ownership ambiguous. Faces, anatomy and motion require visual review."]}
