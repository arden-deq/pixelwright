# SPDX-License-Identifier: Apache-2.0
"""Verify the five Moonwatch keys against their published clean drawings and stage.

Run verify_keys.py ASSET_DIR [--source SOURCE_EXAMPLE]. Output is JSON; exit 0
means the layers, source pixels, playback and visual registration checks passed.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from . import verify as raster
    from .stage import render_background
else:
    import verify as raster
    from stage import render_background

SIZE = raster.WIDTH, raster.HEIGHT
KEYS = ("00-watch", "03-crest", "05-crown", "07d-long", "09-recover")
HOLD_MS = (170, 150, 60, 100, 120)
EFFECT_KEYS = {2, 3}
SOURCE = Path(__file__).resolve().parents[2] / "docs/examples/knight-sword-cels"


def distance(points, mark):
    return float(np.linalg.norm(points - mark, axis=1).min()) if len(points) else None


def point_cloud(mask):
    y, x = np.nonzero(mask)
    return np.column_stack((x, y))


def mark_observations(opaque, marks):
    points = point_cloud(opaque)
    soles = []
    for mark in marks:
        xy = np.asarray(mark, dtype=float)
        local = points[(abs(points[:, 0] - xy[0]) <= 5) & (abs(points[:, 1] - xy[1]) <= 4)]
        nearest = distance(points, xy)
        soles.append(
            {
                "source_target_xy": list(mark),
                "nearest_body_cell": round(nearest, 3) if nearest is not None else None,
                "local_bottom_y": int(local[:, 1].max()) if len(local) else None,
            }
        )
    return soles


def fx_observations(raw, visible, tip):
    clouds = raster.components(raw)
    # Include sizeable streamers without letting a detached single sparkle stand in for the arc.
    major = [c for c in clouds if len(c) >= max(8, 0.2 * len(clouds[0]))]
    visible_major = [c[visible[c[:, 1], c[:, 0]]] for c in major]
    distances = {
        "nearest_raw_to_tip": distance(point_cloud(raw), tip),
        "nearest_overlap_to_tip": distance(point_cloud(raw & ~visible), tip),
        "nearest_major_to_tip": distance(np.concatenate(major), tip) if major else None,
        "nearest_visible_major_to_tip": distance(np.concatenate(visible_major), tip)
        if visible_major
        else None,
    }
    return {
        "registered_tip_xy": tip.tolist(),
        "raw_cells": int(raw.sum()),
        "visible_cells": int(visible.sum()),
        "behind_body_cells": int((raw & ~visible).sum()),
        "component_count": len(clouds),
        "largest_component_cells": len(clouds[0]) if clouds else 0,
        **{k: (round(v, 3) if v is not None else None) for k, v in distances.items()},
    }


def verify(directory, source=SOURCE):
    directory, source = Path(directory), Path(source)
    transport = raster.verify(directory)
    findings = list(transport["findings"])
    frames = []
    metrics = {"frames": frames}
    for key in ("decoded_gif_pixels", "gif_total_ms", "scene_colors", "poster_uniform_cells"):
        if key in transport["metrics"]:
            metrics[key] = transport["metrics"][key]

    def check(condition, message):
        if not condition:
            findings.append(message)

    try:
        spec, _, columns = raster.read_timing(directory / "timing.json")
        records = spec["frames"]
        raster.require(
            columns == len(KEYS) and [r["name"] for r in records] == list(KEYS),
            "Expected the five authored source keys in one row",
        )
        check([r["duration_ms"] for r in records] == list(HOLD_MS), "Five-key variable pose timing differs")
        atlas_size = SIZE[0] * len(KEYS), SIZE[1]
        sheets = {
            name: raster.read_png(directory / (name + ".png"), atlas_size)
            for name in ("body", "fx", "knight", "scene")
        }

        original = source / "assets"
        source_timing, _, source_cols = raster.read_timing(original / "timing.json")
        source_frames = {r["name"]: r for r in source_timing["frames"]}
        source_size = SIZE[0] * source_cols, SIZE[1] * math.ceil(len(source_frames) / source_cols)
        clean_atlas = raster.read_png(original / "knight.png", source_size)
        clean_scenes = raster.read_png(original / "scene.png", source_size)
        source_spec = json.loads((source / "cels.json").read_bytes())
        poses = {r["name"]: r for r in source_spec["frames"]}
        registration = {r["name"]: r for r in json.loads((original / "registration.json").read_bytes())}
        stage_record = source_spec["stage"]
        stage_path = source / stage_record["source"]
        raster.require(
            raster.digest(stage_path.read_bytes()) == stage_record["sha256"], "Source stage hash differs"
        )
        stage = Image.fromarray(raster.read_png(stage_path, SIZE))

        for i, name in enumerate(KEYS):
            body, fx, knight, scene = (
                raster.slot(sheets[k], i, columns) for k in ("body", "fx", "knight", "scene")
            )
            source_frame = source_frames[name]
            index = source_frame["index"]
            clean = raster.slot(clean_atlas, index, source_cols)
            source_scene = raster.slot(clean_scenes, index, source_cols)
            check(
                raster.digest(clean.tobytes()) == source_frame["knight_rgba_sha256"]
                and raster.digest(source_scene.tobytes()) == source_frame["scene_rgba_sha256"],
                f"{name}: clean source pixels differ from their published hashes",
            )
            check(np.array_equal(body, clean), f"{name}: body differs from clean source cel")
            for layer, cells in (("body", body), ("fx", fx), ("knight", knight)):
                alpha = cells[:, :, 3]
                mask = alpha != 0
                check(not np.any((alpha != 0) & (alpha != 255)), f"{name}: partial alpha in {layer}")
                check(
                    not (mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()),
                    f"{name}: {layer} meets stage border",
                )
            body_mask = body[:, :, 3] == 255
            raw = fx[:, :, 3] == 255
            visible = raw & ~body_mask
            expected_active = i in EFFECT_KEYS
            check(bool(raw.any()) == expected_active, f"{name}: FX on wrong key or missing")
            combined = Image.alpha_composite(Image.fromarray(fx), Image.fromarray(body))
            check(np.array_equal(knight, np.asarray(combined)), f"{name}: combined differs from body over FX")
            # Render the shadow from the clean body only. Replay independently once more
            # from the saved original scene by replacing just the exposed FX cells.
            shaded = render_background(Image.fromarray(clean), stage)
            check(
                np.array_equal(scene, np.asarray(Image.alpha_composite(shaded, combined))),
                f"{name}: scene differs from clean stage, body shadow and layers",
            )
            expected_scene = source_scene.copy()
            expected_scene[visible] = fx[visible]
            check(np.array_equal(scene, expected_scene), f"{name}: scene changed outside the visible effect")
            if not expected_active:
                check(
                    np.array_equal(knight, clean) and np.array_equal(scene, source_scene),
                    f"{name}: clean hold differs from its source",
                )

            marks = mark_observations(body_mask, poses[name]["target_landmarks"])
            for foot in marks:
                check(
                    foot["nearest_body_cell"] is not None
                    and foot["nearest_body_cell"] <= 2.5
                    and foot["local_bottom_y"] is not None
                    and abs(foot["local_bottom_y"] - foot["source_target_xy"][1]) <= 2,
                    f"{name}: body misses registered boot baseline",
                )
            tip = np.asarray(registration[name]["blade"]["tip"]["xy"], dtype=float)
            actual_tip_distance = distance(point_cloud(body_mask), tip)
            check(
                actual_tip_distance is not None and actual_tip_distance <= 3,
                f"{name}: registered tip misses body",
            )
            effect = fx_observations(raw, visible, tip)
            if expected_active:
                check(effect["visible_cells"] >= 8, f"{name}: effect has insufficient exposed cells")
                d = effect["nearest_major_to_tip"]
                check(d is not None and d <= 3, f"{name}: main effect misses registered blade tip")
                vd = effect["nearest_visible_major_to_tip"]
                check(vd is not None and vd <= 6, f"{name}: exposed effect misses registered blade tip")
                overlap = effect["nearest_overlap_to_tip"]
                check(
                    overlap is not None and overlap <= 3,
                    f"{name}: effect does not touch the rendered blade tip",
                )
            frames.append(
                {
                    "index": i,
                    "name": name,
                    "source_index": index,
                    "duration_ms": records[i]["duration_ms"],
                    "source_body_rgba_sha256": source_frame["knight_rgba_sha256"],
                    "boot_marks": marks,
                    "tip_to_body_cells": round(actual_tip_distance, 3)
                    if actual_tip_distance is not None
                    else None,
                    "fx": effect,
                }
            )
        metrics["source_example"] = source.name
        metrics["active_fx_indices"] = [f["index"] for f in frames if f["fx"]["raw_cells"]]
        metrics["clean_indices"] = [f["index"] for f in frames if not f["fx"]["raw_cells"]]
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        AttributeError,
        EOFError,
        OverflowError,
    ) as error:
        findings.append(str(error))
    return {"status": "fail" if findings else "pass", "findings": findings, "metrics": metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_dir", type=Path)
    parser.add_argument("--source", default=SOURCE, type=Path)
    args = parser.parse_args()
    result = verify(args.asset_dir, args.source)
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result["status"] == "pass" else 2)
