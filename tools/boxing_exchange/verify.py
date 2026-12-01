"""Verify the stored 36-frame boxing exchange from its decoded artwork."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

WIDTH, HEIGHT = 256, 144
COUNT, COLUMNS, SCALE = 36, 6, 3
SIDES = ("left", "right")
BADGES = {"left": "#ffdb79", "right": "#aeedc3"}
SOLE = "#343447"
GLOVE_COLORS = {
    "left": ("#783044", "#b23f46", "#d95949", "#ef7955", "#ffab72"),
    "right": ("#174249", "#21665f", "#339385", "#55b69b", "#91dab1"),
}
SKIN_COLORS = {
    "left": ("#432937", "#683942", "#914d46", "#b76b51", "#d99062", "#f2b378"),
    "right": ("#704048", "#9d5550", "#be7560", "#df9872", "#f2bd90", "#ffdbac"),
}
FLOOR = {"near_foot": 130, "far_foot": 127}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pixel(color):
    require(isinstance(color, str) and re.fullmatch("#[a-fA-F0-9]{6}", color), "Invalid RGB color")
    return int.from_bytes(bytes.fromhex(color[1:]) + b"\xff", "little")


def key_image(rgba):
    return np.ascontiguousarray(rgba).view("<u4").reshape(rgba.shape[:2])


def png(path, size):
    with Image.open(path) as image:
        require(
            image.format == "PNG" and image.n_frames == 1 and image.size == size,
            f"{path.name}: expected a single PNG of size {size}",
        )
        return np.asarray(image.convert("RGBA"))


def frame(atlas, index):
    x, y = index % COLUMNS * WIDTH, index // COLUMNS * HEIGHT
    return atlas[y : y + HEIGHT, x : x + WIDTH]


def point(value):
    require(
        isinstance(value, list) and len(value) == 2 and all(type(n) is int for n in value),
        "Expected native integer [x, y] coordinates",
    )
    x, y = value
    require(0 <= x < WIDTH and 0 <= y < HEIGHT, f"Point outside frame: {value}")
    return x, y


def region(x, y, radius):
    return np.s_[
        max(0, y - radius) : min(HEIGHT, y + radius + 1), max(0, x - radius) : min(WIDTH, x + radius + 1)
    ]


def contact_gap(source_mask, target_mask):
    """Chebyshev distance between actual subject pixels in a small contact region."""
    a, b = np.argwhere(source_mask), np.argwhere(target_mask)
    if not len(a) or not len(b):
        return None
    return int(np.abs(a[:, None] - b).max(axis=2).min())


def observed_sole(colors, x, y):
    """Center of the contiguous outsole stripe nearest the authored foot."""
    samples = np.flatnonzero(colors[y] == pixel(SOLE))
    if not len(samples):
        return None
    runs = np.split(samples, np.flatnonzero(np.diff(samples) != 1) + 1)
    neighboring = [run for run in runs if run[0] - 2 <= x <= run[-1] + 2 and len(run) >= 5]
    if not neighboring:
        return None
    run = min(neighboring, key=lambda piece: abs((piece[0] + piece[-1]) / 2 - x))
    return [(int(run[0]) + int(run[-1])) / 2, y]


def verify(directory, *, require_receipts=True):
    root = Path(directory)
    findings, metrics = [], {"frames_examined": 0, "contacts": [], "fighters": {}}

    def check(condition, message):
        if not condition:
            findings.append(message)

    try:
        spec = json.loads((root / "animation.json").read_bytes())
        frames = spec["frames"]
        require(
            spec["frame_size"] == [WIDTH, HEIGHT]
            and spec["columns"] == COLUMNS
            and spec["rows"] == COUNT // COLUMNS
            and spec["scale"] == SCALE
            and spec["loop"] is True
            and len(frames) == COUNT,
            "Frame size, columns or number of frames differs from the frozen 256x144 / 6x6 contract",
        )
        require(
            isinstance(spec["palette"], list) and 1 <= len(spec["palette"]) <= 256,
            "Expected a shared palette of at most 256 entries",
        )
        palette = {pixel(color) for color in spec["palette"]}
        require(len(palette) == len(spec["palette"]), "Duplicate palette entries")
        poster_index = spec["poster_frame"]
        require(type(poster_index) is int and 0 <= poster_index < COUNT, "Invalid poster frame")
        native_size = WIDTH * COLUMNS, HEIGHT * (COUNT // COLUMNS)
        names = {
            "scene": "scene-sheet",
            "arena": "arena-sheet",
            "effects": "effects-sheet",
            "left": "left",
            "right": "right",
            "duo": "duo",
        }
        atlases = {name: png(root / (basename + ".png"), native_size) for name, basename in names.items()}
        for name, atlas in atlases.items():
            allowed = palette if name in ("arena", "scene") else palette | {0}
            used = set(np.unique(key_image(atlas)).tolist())
            check(used <= allowed, f"{name}: a decoded RGBA entry violates color/alpha policy")

        records = {
            side: {
                "centers": [],
                "bottoms": [],
                "hashes": set(),
                "sole_errors": [],
                "badge_sizes": [],
                "crown_designs": set(),
                "ankles": [],
                "observed_soles": [],
                "gloves": [],
            }
            for side in SIDES
        }
        durations, contact_sides, contact_frames, effect_frames = [], set(), set(), []
        for index, entry in enumerate(frames):
            require(entry["index"] == index, f"Frame {index}: index differs")
            order = entry["order"]
            require(
                isinstance(order, list) and sorted(order) == ["left", "right"],
                f"Frame {index}: invalid z-order",
            )
            duration = entry["duration_ms"]
            require(
                type(duration) is int and 10 <= duration <= 1000 and duration % 10 == 0,
                f"Frame {index}: invalid GIF timing",
            )
            durations.append(duration)
            layers = {name: frame(atlas, index) for name, atlas in atlases.items()}
            actors = np.zeros_like(layers["arena"])
            for name in order:
                mask = layers[name][:, :, 3] == 255
                actors[mask] = layers[name][mask]
            check(np.array_equal(actors, layers["duo"]), f"Frame {index}: combined actor sheet differs")
            composed = layers["arena"].copy()
            for foreground in (actors, layers["effects"]):
                mask = foreground[:, :, 3] == 255
                composed[mask] = foreground[mask]
            check(
                np.array_equal(composed, layers["scene"]),
                f"Frame {index}: decoded layers do not reconstruct scene",
            )
            if np.any(layers["effects"][:, :, 3]):
                effect_frames.append(index)

            colors = {side: key_image(layers[side]) for side in SIDES}
            glove_masks = {
                side: np.isin(colors[side], [pixel(s) for s in GLOVE_COLORS[side]]) for side in SIDES
            }
            for side in SIDES:
                pose, data = entry[side], records[side]
                visible = layers[side][:, :, 3] != 0
                ys, xs = np.nonzero(visible)
                require(len(xs), f"Frame {index}: {side} missing")
                data["centers"].append([float(xs.mean()), float(ys.mean())])
                data["hashes"].add(hashlib.sha256(layers[side].tobytes()).digest())
                data["bottoms"].append(int(ys.max()))
                head_x, head_y = point(pose["head"])
                crown = colors[side][head_y - 15 : head_y - 9, head_x - 5 : head_x + 6]
                check(
                    crown.shape == (6, 11) and len(np.unique(crown)) >= 4,
                    f"Frame {index}: {side} registered crown motif is missing",
                )
                data["crown_designs"].add(hashlib.sha256(crown.tobytes()).hexdigest())
                hip_x, hip_y = point(pose["hip"])
                badge_mask = colors[side] == pixel(BADGES[side])
                near_badge = int(badge_mask[region(hip_x, hip_y - 4, 4)].sum())
                data["badge_sizes"].append(near_badge)
                check(
                    near_badge >= 2 and int(badge_mask.sum()) == near_badge,
                    f"Frame {index}: {side} waistband motif missing or displaced",
                )
                check(
                    not np.any(colors[side] == pixel(BADGES["right" if side == "left" else "left"])),
                    f"Frame {index}: {side} contains the other fighter's badge",
                )
                feet = [point(pose[k]) for k in ("near_foot", "far_foot")]
                measured_feet = {}
                for joint, (x, y) in zip(FLOOR, feet, strict=True):
                    measured = observed_sole(colors[side], x, y)
                    measured_feet[joint] = measured
                    if measured is None or abs(x - measured[0]) > 4:
                        data["sole_errors"].append([index, x, y])
                data["observed_soles"].append(measured_feet)
                check(
                    ys.max() == max(y for _, y in feet),
                    f"Frame {index}: {side} bottom differs from declared soles",
                )
                data["ankles"].append(feet)
                gloves = [point(pose[k]) for k in ("near_glove", "far_glove")]
                data["gloves"].append(gloves)
                for x, y in gloves:
                    check(
                        np.any(glove_masks[side][region(x, y, 4)]),
                        f"Frame {index}: {side} glove landmark has no glove ink",
                    )

            require(isinstance(entry["contacts"], list), f"Frame {index}: expected contacts list")
            for contact in entry["contacts"]:
                attacker = contact["attacker"]
                require(
                    attacker in SIDES
                    and contact["glove"] in ("near_glove", "far_glove")
                    and contact["target"] in ("near_glove", "far_glove", "chest"),
                    f"Frame {index}: invalid contact",
                )
                defender = "right" if attacker == "left" else "left"
                x, y = point(contact["point"])
                source = point(entry[attacker][contact["glove"]])
                target = point(entry[defender][contact["target"]])
                contact_frames.add(index)
                contact_sides.add(attacker)
                check(
                    math.dist((x, y), source) <= 12 and math.dist((x, y), target) <= 16,
                    f"Frame {index}: contact point misses named features",
                )
                patch = region(x, y, 6)
                receiver = (
                    glove_masks[defender]
                    if contact["target"].endswith("glove")
                    else np.isin(colors[defender], [pixel(s) for s in SKIN_COLORS[defender]])
                )
                gap = contact_gap(glove_masks[attacker][patch], receiver[patch])
                overlap = int(np.count_nonzero(glove_masks[attacker][patch] & receiver[patch]))
                metrics["contacts"].append(
                    {
                        "frame": index,
                        "attacker": attacker,
                        "point": [x, y],
                        "pixel_gap": gap,
                        "overlap_cells_in_contact_window": overlap,
                    }
                )
                check(
                    gap is not None and gap <= 2,
                    f"Frame {index}: {attacker} contact lacks touching colored contours",
                )
            metrics["frames_examined"] += 1

        check(
            len(contact_frames) >= 3 and contact_sides == set(SIDES),
            "Exchange needs three contact frames and both attackers",
        )
        check(
            all(i in effect_frames for i in contact_frames),
            "At least one impact frame lacks an actual effect",
        )
        metrics["effect_frames"] = effect_frames
        for side, data in records.items():
            centers = np.asarray(data["centers"])
            changes = np.linalg.norm(np.roll(centers, -1, axis=0) - centers, axis=1)
            feet = np.asarray(data["ankles"])
            gloves = np.asarray(data["gloves"])
            glove_travel = np.ptp(gloves, axis=0)
            seam_gloves = np.linalg.norm(gloves[-1] - gloves[0], axis=1)
            metrics["fighters"][side] = {
                "distinct_rendered_poses": len(data["hashes"]),
                "distinct_registered_crowns": len(data["crown_designs"]),
                "max_center_step": round(float(changes.max()), 3),
                "loop_center_step": round(float(changes[-1]), 3),
                "foot_y_range": [int(feet[:, :, 1].min()), int(feet[:, :, 1].max())],
                "bottom_y_range": [min(data["bottoms"]), max(data["bottoms"])],
                "sole_errors": data["sole_errors"],
                "minimum_badge_cells": min(data["badge_sizes"]),
                "glove_xy_travel": glove_travel.tolist(),
                "loop_glove_steps": np.round(seam_gloves, 3).tolist(),
            }
            check(len(data["crown_designs"]) == 1, f"{side}: registered crown changes between frames")
            support_drifts = []
            for i, entry in enumerate(frames):
                next_i = (i + 1) % COUNT
                planted = entry["planted_feet"][side]
                require(
                    isinstance(planted, list)
                    and planted
                    and len(set(planted)) == len(planted)
                    and set(planted) <= set(FLOOR),
                    f"Frame {i}: {side} has no declared support",
                )
                for joint in planted:
                    first = data["observed_soles"][i][joint]
                    second = data["observed_soles"][next_i][joint]
                    check(
                        first is not None and second is not None and first[1] == second[1] == FLOOR[joint],
                        f"Frame {i} -> {next_i}: {side} {joint} lacks grounded support",
                    )
                    if first is not None and second is not None:
                        drift = math.dist(first, second)
                        support_drifts.append(drift)
                        check(
                            drift == 0, f"Frame {i} -> {next_i}: {side} {joint} outsole slid {drift:g} cells"
                        )
            metrics["fighters"][side]["planted_intervals_checked"] = len(support_drifts)
            metrics["fighters"][side]["max_planted_sole_drift"] = max(support_drifts, default=None)
            check(not data["sole_errors"], f"{side}: declared foot has no measured outsole")
            check(
                len(data["hashes"]) >= 12 and glove_travel[:, 0].max() >= 12,
                f"{side}: exchange lacks distinct rendered poses or glove travel",
            )
            check(
                changes.max() <= 18 and changes[-1] <= 6,
                f"{side}: center discontinuity in sequence or loop seam",
            )
            check(seam_gloves.max() <= 12, f"{side}: gloves jump on the loop boundary")
            check(
                max(data["bottoms"]) - min(data["bottoms"]) <= 4,
                f"{side}: planted floor line varies by over four cells",
            )

        check(
            records["left"]["crown_designs"].isdisjoint(records["right"]["crown_designs"]),
            "The two fighters have identical crown motifs",
        )
        enlarged_size = WIDTH * SCALE, HEIGHT * SCALE
        with Image.open(root / "boxing.gif") as gif:
            require(
                gif.format == "GIF"
                and gif.size == enlarged_size
                and gif.n_frames == COUNT
                and gif.info.get("loop") == 0,
                "GIF dimensions, frame count, or loop metadata differs",
            )
            for i, duration in enumerate(durations):
                gif.seek(i)
                actual = np.asarray(gif.convert("RGBA"))
                native = frame(atlases["scene"], i)
                check(gif.info.get("duration") == duration, f"GIF frame {i}: encoded duration differs")
                check(
                    np.all(actual.reshape(HEIGHT, SCALE, WIDTH, SCALE, 4) == native[:, None, :, None, :]),
                    f"GIF frame {i}: decoded colors or enlargement differs",
                )
        metrics["gif_total_ms"] = sum(durations)
        source = root / "poster.png"
        poster = png(source, enlarged_size)
        chosen = frame(atlases["scene"], poster_index)
        check(
            np.array_equal(png(root / "poster-native.png", (WIDTH, HEIGHT)), chosen),
            "Native poster differs from the declared scene frame",
        )
        check(
            np.all(poster.reshape(HEIGHT, SCALE, WIDTH, SCALE, 4) == chosen[:, None, :, None, :]),
            "Poster differs from the declared native frame",
        )
        audit = root / "audit"
        report = json.loads((audit / "report.json").read_bytes())
        profile_bytes = (root / "poster-profile.json").read_bytes()
        profile = json.loads(profile_bytes)
        check(
            profile.get("logical_size") == f"{WIDTH}x{HEIGHT}"
            and profile.get("scale") == SCALE
            and profile.get("alpha") == "opaque"
            and {pixel(s[:7]) for s in profile["allowed_palette"]} == palette
            and all(
                len(s) == 7 or (len(s) == 9 and s[-2:].lower() == "ff") for s in profile["allowed_palette"]
            ),
            "Poster profile differs from the declared canvas, scale or palette",
        )
        check(
            report["status"] == "pass"
            and report["provenance"]["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
            and report["provenance"]["profile_sha256"] == hashlib.sha256(profile_bytes).hexdigest()
            and report["contract"] == profile
            and report["metrics"]["uniform_rgba_cells"] == WIDTH * HEIGHT
            and report["metrics"]["nonuniform_rgba_cells"] == 0,
            "Poster pixel audit differs from the saved PNG",
        )
        lines = png(audit / "grid_lines.png", enlarged_size)
        overlay = png(audit / "grid_overlay.png", enlarged_size)
        y, x = np.ogrid[: enlarged_size[1], : enlarged_size[0]]
        check(
            np.array_equal(lines[:, :, 3] > 0, (x % SCALE == 0) | (y % SCALE == 0)),
            "Grid omits or shifts a cell boundary",
        )
        expected_overlay = Image.alpha_composite(Image.fromarray(poster), Image.fromarray(lines))
        check(
            np.array_equal(overlay, np.asarray(expected_overlay)),
            "Diagnostic overlay differs from poster plus grid",
        )
        metrics["poster_uniform_cells"] = WIDTH * HEIGHT
    except (OSError, KeyError, TypeError, ValueError, IndexError, EOFError, OverflowError) as exc:
        findings.append(f"Cannot verify exchange: {exc}")
    result = {"status": "fail" if findings else "pass", "findings": findings, "metrics": metrics}
    if require_receipts:
        try:
            inventory = json.loads((root / "files.json").read_bytes())
            files = {}
            for path in root.rglob("*"):
                require(not path.is_symlink(), f"Unexpected link in the saved bundle: {path.name}")
                if path.is_file() and path != root / "files.json":
                    files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
            check(files == inventory, "Stored file inventory or hashes differ from disk")
            check(
                json.loads((root / "verification.json").read_bytes()) == result,
                "Saved verification differs from independent measurements",
            )
        except (OSError, ValueError) as exc:
            findings.append(f"Cannot verify saved receipts: {exc}")
        if findings:
            result["status"] = "fail"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    result = verify(parser.parse_args().directory)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "pass" else 2)
