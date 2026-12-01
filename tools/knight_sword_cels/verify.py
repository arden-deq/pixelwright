"""Reopen a knight sprite atlas and its GIF. Run verify.py ASSET_DIR for JSON.

A native cell is one 256x144-frame pixel. Color families and silhouette groups
are observations from the knight sheet, without inferred joints or foot plants.
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boxing_redraw.verify import (
    HEIGHT,
    SCALE,
    WIDTH,
    read_png,
    read_timing,
    require,
    rgb_keys,
    slot,
)


def components(mask):
    """Eight-connected foreground islands, in descending area order."""
    h, w = mask.shape
    remaining = set(np.flatnonzero(mask).tolist())
    islands = []
    while remaining:
        stack = [remaining.pop()]
        points = []
        while stack:
            idx = stack.pop()
            y, x = divmod(idx, w)
            points.append((x, y))
            for ny in range(max(0, y - 1), min(h, y + 2)):
                for nx in range(max(0, x - 1), min(w, x + 2)):
                    nxt = ny * w + nx
                    if nxt in remaining:
                        remaining.remove(nxt)
                        stack.append(nxt)
        islands.append(np.array(points, dtype=int))
    return sorted(islands, key=lambda a: (-len(a), int(a[:, 1].min()), int(a[:, 0].min())))


def blade_trace(cyan, center):
    """Find a straight band of cyan samples; palette gaps can split a blade into several islands."""
    ys, xs = np.nonzero(cyan)
    if len(xs) < 5:
        return None
    points = np.column_stack((xs, ys))
    best, best_score = None, 0.0
    for angle in np.deg2rad(np.arange(0, 180, 2)):
        axis = np.array([np.cos(angle), np.sin(angle)])
        cross = points @ np.array([-axis[1], axis[0]])
        bins = np.rint(cross).astype(int)
        origin = bins.min()
        counts = np.bincount(bins - origin)
        # Three neighboring one-cell bins tolerate the stair steps of a thin highlight.
        peak = np.convolve(counts, [1, 1, 1], mode="full")
        for _ in range(2):
            index = int(np.argmax(peak))
            if peak[index] < 5:
                break
            chosen = points[np.abs(cross - (origin + index - 1)) <= 1.6]
            peak[max(0, index - 3) : index + 4] = 0
            if len(chosen) < 5:
                continue
            along = chosen @ axis
            order = along.argsort()
            # Separate unrelated highlights across an empty interval on the candidate line.
            for group in np.split(order, np.flatnonzero(np.diff(along[order]) > 6) + 1):
                if len(group) < 5:
                    continue
                span = float(np.ptp(along[group]))
                score = span * min(1.0, len(group) / max(1, span * 0.5))
                if score > best_score:
                    best, best_score = chosen[group], score
    if best is None:
        return None
    centered = best - best.mean(axis=0)
    variance, axes = np.linalg.eigh(centered.T @ centered / len(best))
    along = centered @ axes[:, -1]
    ends = best[[int(np.argmin(along)), int(np.argmax(along))]]
    distal = int(np.argmax(np.linalg.norm(ends - center, axis=1)))
    return {
        "band_cells": len(best),
        "span_cells": round(float(np.ptp(along)), 2),
        "cross_axis_rms_cells": round(math.sqrt(max(0, variance[0])), 2),
        "near_endpoint_xy": ends[1 - distal].tolist(),
        "distal_endpoint_xy": ends[distal].tolist(),
    }


def boot_groups(opaque, armor):
    """Measure lower visible silhouettes containing metal; a low blade or cloak may enter the band."""
    ys = np.flatnonzero(armor.sum(axis=1) >= 2)
    if len(ys) < 2:
        return []
    band = np.zeros_like(opaque)
    band_top = max(0, int(ys[-1]) - max(5, round(float(np.ptp(ys)) * 0.10)))
    band[band_top:] = opaque[band_top:]
    groups = []
    for points in components(band):
        xs, ys = points.T
        metal = int(armor[ys, xs].sum())
        if len(points) < 6 or metal < 2:
            continue
        bottom = int(ys.max())
        groups.append(
            {
                "x_range": [int(xs.min()), int(xs.max())],
                "bottom_y": bottom,
                "bottom_x_midpoint": float(np.median(xs[ys == bottom])),
                "visible_cells": len(xs),
                "metal_color_cells": metal,
            }
        )
    return sorted(groups, key=lambda item: item["x_range"])


def observe(frame):
    opaque = frame[:, :, 3] == 255
    hsv = np.asarray(Image.fromarray(frame).convert("RGB").convert("HSV"), dtype=float) / 255
    hue, sat, val = hsv.transpose(2, 0, 1)
    hue *= 360
    crimson = opaque & ((hue < 16) | (hue > 335)) & (sat >= 0.44) & (val >= 0.22)
    brass = opaque & (hue >= 23) & (hue <= 61) & (sat >= 0.34) & (val >= 0.39)
    cobalt = opaque & (hue >= 208) & (hue <= 266) & (sat >= 0.25) & (val >= 0.18)
    silver = opaque & (sat <= 0.26) & (val >= 0.45)
    light_blue = opaque & (hue >= 170) & (hue <= 207) & (val >= 0.50)
    cyan = light_blue & (sat >= 0.40)
    armor = silver | cobalt
    ys, xs = np.nonzero(armor)
    split_y = int(np.median(ys)) if len(xs) else HEIGHT // 2
    reference = np.median(np.column_stack((xs, ys)), axis=0) if len(xs) else (WIDTH / 2, HEIGHT / 2)
    masks = {
        "upper_crimson": crimson[:split_y],
        "lower_crimson": crimson[split_y:],
        "brass": brass,
        "cobalt": cobalt,
        "silver": silver,
        "cyan": cyan,
    }
    islands = components(opaque)
    trace = blade_trace(cyan, reference)
    if trace is not None:
        trace["colors_used"] = "saturated_cyan"
    else:
        trace = blade_trace(light_blue & (sat >= 0.25), reference)
        if trace is not None:
            trace["colors_used"] = "includes_pale_cyan"
    return {
        "marker_cells": {name: int(mask.sum()) for name, mask in masks.items()},
        "crimson_split_y": split_y,
        "cyan_trace": trace,
        "lower_metal_silhouettes": boot_groups(opaque, armor),
        "opaque_component_count": len(islands),
        "largest_component_cells": len(islands[0]) if islands else 0,
        "opaque_cells": int(opaque.sum()),
    }


def enlarged_matches(image, native):
    return np.all(image.reshape(HEIGHT, SCALE, WIDTH, SCALE, 4) == native[:, None, :, None, :])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect_poster(base, spec, native):
    size = (WIDTH * SCALE, HEIGHT * SCALE)
    poster = read_png(base / "poster.png", size)
    require(
        np.array_equal(read_png(base / "poster-native.png", (WIDTH, HEIGHT)), native)
        and enlarged_matches(poster, native),
        "Poster differs from the designated native scene",
    )
    profile_bytes = (base / "poster-profile.json").read_bytes()
    report = json.loads((base / "audit/report.json").read_bytes())
    profile = json.loads(profile_bytes)
    require(
        profile["logical_size"] == f"{WIDTH}x{HEIGHT}"
        and profile["scale"] == SCALE
        and profile["alpha"] == "opaque"
        and set(profile["allowed_palette"]) == set(spec["palette"])
        and profile["max_colors"] == len(spec["palette"])
        and report["contract"] == profile
        and report["status"] == "pass"
        and report["metrics"]["uniform_rgba_cells"] == WIDTH * HEIGHT
        and report["metrics"]["nonuniform_rgba_cells"] == 0
        and report["provenance"]["source_sha256"] == digest((base / "poster.png").read_bytes())
        and report["provenance"]["profile_sha256"] == digest(profile_bytes),
        "Poster audit or profile differs from saved artwork",
    )
    lines = read_png(base / "audit/grid_lines.png", size)
    y, x = np.ogrid[: size[1], : size[0]]
    require(
        np.array_equal(lines[:, :, 3] > 0, (x % SCALE == 0) | (y % SCALE == 0)),
        "Grid omits or shifts a native cell boundary",
    )
    overlay = np.asarray(Image.alpha_composite(Image.fromarray(poster), Image.fromarray(lines)))
    require(
        np.array_equal(read_png(base / "audit/grid_overlay.png", size), overlay),
        "Grid overlay differs from the poster plus grid",
    )


def verify(directory):
    base = Path(directory)
    findings = []
    frames = []
    metrics = {
        "frames": frames,
        "observation_scope": (
            "Upper/lower crimson are split at median metal height. Metal and leather colors can share highlights. "
            "The cyan endpoint is the end of an observed highlight band. Lower silhouette groups can merge, move or include "
            "adjacent garments. These measurements provide visual review cues for costume, blade and boots."
        ),
    }

    def check(condition, message):
        if not condition:
            findings.append(message)

    try:
        spec, palette, columns = read_timing(base / "timing.json")
        records = spec["frames"]
        count, rows = len(records), math.ceil(len(records) / columns)
        require(
            isinstance(spec.get("palette"), list) and palette and len(palette) == len(spec["palette"]),
            "Missing or duplicate global palette entries",
        )
        atlas_size = WIDTH * columns, HEIGHT * rows
        actor = read_png(base / "knight.png", atlas_size)
        scene = read_png(base / "scene.png", atlas_size)
        for i in range(count, rows * columns):
            for name, sheet in (("knight", actor), ("scene", scene)):
                check(not slot(sheet, i, columns)[:, :, 3].any(), f"{name} slot {i}: nontransparent padding")
        global_actor, global_scene, shapes = set(), set(), {}
        with Image.open(base / "swing.gif") as gif:
            require(
                gif.format == "GIF"
                and gif.size == (WIDTH * SCALE, HEIGHT * SCALE)
                and gif.n_frames == count
                and gif.info.get("loop") == 0,
                "swing.gif: canvas, frame count or loop differs from schedule",
            )
            for i, record in enumerate(records):
                knight, stage = slot(actor, i, columns), slot(scene, i, columns)
                alpha = knight[:, :, 3]
                opaque = alpha == 255
                check(opaque.any() and (alpha == 0).any(), f"Frame {i}: missing knight or transparency")
                check(not ((alpha != 0) & (alpha != 255)).any(), f"Frame {i}: partial alpha in knight")
                check(
                    not (opaque[0].any() or opaque[-1].any() or opaque[:, 0].any() or opaque[:, -1].any()),
                    f"Frame {i}: knight meets the stage border",
                )
                check((stage[:, :, 3] == 255).all(), f"Frame {i}: nonopaque occupied scene")
                check(np.array_equal(knight[opaque], stage[opaque]), f"Frame {i}: knight differs from scene")
                stage_hash = digest(stage.tobytes())
                expected = {
                    "index": i,
                    "origin": [i % columns * WIDTH, i // columns * HEIGHT],
                    "knight_rgba_sha256": digest(knight.tobytes()),
                    "scene_rgba_sha256": stage_hash,
                }
                for key, value in expected.items():
                    check(record.get(key) == value, f"Frame {i}: invalid {key}")
                if opaque.any():
                    y, x = np.nonzero(opaque)
                    cropped = knight[y.min() : y.max() + 1, x.min() : x.max() + 1].copy()
                    cropped[cropped[:, :, 3] == 0] = 0
                    signature = (cropped.shape, digest(cropped.tobytes()))
                    if signature in shapes:
                        findings.append(
                            f"Frame {i}: position-normalized duplicate knight pose of frame {shapes[signature]}"
                        )
                    shapes.setdefault(signature, i)
                actor_colors = set(np.unique(rgb_keys(knight)[opaque]).tolist())
                scene_colors = set(np.unique(rgb_keys(stage)).tolist())
                global_actor.update(actor_colors)
                global_scene.update(scene_colors)
                gif.seek(i)
                check(gif.info.get("duration") == record["duration_ms"], f"GIF frame {i}: duration differs")
                check(
                    enlarged_matches(np.asarray(gif.convert("RGBA")), stage),
                    f"GIF frame {i}: pixels differ from exact 3x native cells",
                )
                observation = observe(knight)
                for name, cells in observation["marker_cells"].items():
                    check(cells >= 3, f"Frame {i}: insufficient visible {name} color")
                frames.append(
                    {
                        "index": i,
                        "name": record["name"],
                        "duration_ms": record["duration_ms"],
                        "knight_colors": len(actor_colors),
                        "scene_colors": len(scene_colors),
                        **observation,
                    }
                )
        check(
            len(global_scene | global_actor) <= 256, "Scene and knight exceed the 256-color global RGB budget"
        )
        check(global_scene | global_actor == palette, "Decoded palette differs from timing.json")
        poster_index = spec["poster_frame"]
        require(type(poster_index) is int and 0 <= poster_index < count, "Invalid poster_frame")
        inspect_poster(base, spec, slot(scene, poster_index, columns))
        metrics.update(
            frame_count=count,
            frame_size=[WIDTH, HEIGHT],
            scale=SCALE,
            atlas_columns=columns,
            atlas_rows=rows,
            trailing_slots=rows * columns - count,
            unique_position_normalized_poses=len(shapes),
            knight_colors=len(global_actor),
            scene_colors=len(global_scene),
            gif_total_ms=sum(r["duration_ms"] for r in records),
            decoded_gif_pixels=count * WIDTH * HEIGHT * SCALE**2,
            poster_uniform_cells=WIDTH * HEIGHT,
            frames_with_all_marker_colors=sum(min(f["marker_cells"].values()) >= 3 for f in frames),
            frames_with_two_lower_metal_silhouettes=sum(
                len(f["lower_metal_silhouettes"]) == 2 for f in frames
            ),
            frames_with_measured_cyan_band=sum(f["cyan_trace"] is not None for f in frames),
        )
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        AttributeError,
        EOFError,
        OverflowError,
    ) as exc:
        findings.append(str(exc))
    return {"status": "fail" if findings else "pass", "findings": findings, "metrics": metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_dir", type=Path)
    report = verify(parser.parse_args().asset_dir)
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(0 if report["status"] == "pass" else 2)
