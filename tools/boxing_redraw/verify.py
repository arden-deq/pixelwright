"""Reopen the redraw atlas and GIF. Run with Python 3.12+, Pillow and NumPy.

timing.json supplies frame_size [256,144] and an ordered list of {name,duration_ms}
frames. It accepts 1..128 columns, defaulting to four for legacy schedules.
Optional global_palette entries are #RRGGBB strings.
fighters.png and scene.png share row-major slots; unused slots are transparent.
boxing.gif is a forever-looping, 3x nearest-neighbor view of the occupied slots.
The CLI writes JSON to stdout, leaves the bundle intact, and exits 0 on PASS
or 2 for a missing, mismatched or malformed bundle.
"""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

WIDTH, HEIGHT = 256, 144
DEFAULT_COLUMNS, SCALE = 4, 3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_png(path, size):
    with path.open("rb") as stream:
        header = stream.read(29)
    require(
        header[:8] == b"\x89PNG\r\n\x1a\n" and len(header) == 29 and header[24] in (1, 2, 4, 8),
        f"{path.name}: expected a PNG losslessly expandable to RGBA8",
    )
    with Image.open(path) as image:
        require(
            image.format == "PNG" and image.n_frames == 1 and not image.is_animated and image.size == size,
            f"{path.name}: expected a static PNG of size {size[0]}x{size[1]}",
        )
        return np.array(image.convert("RGBA"))


def slot(sheet, index, columns):
    x, y = index % columns * WIDTH, index // columns * HEIGHT
    return sheet[y : y + HEIGHT, x : x + WIDTH]


def rgb_keys(frame):
    return np.ascontiguousarray(frame).view("<u4").reshape(frame.shape[:2]) & 0xFFFFFF


def read_timing(path):
    spec = json.loads(path.read_bytes())
    require(
        isinstance(spec, dict) and spec.get("frame_size") == [WIDTH, HEIGHT],
        "timing.json: expected 256x144 frames",
    )
    columns = spec.get("columns", DEFAULT_COLUMNS)
    require(type(columns) is int and 1 <= columns <= 128, "timing.json: columns must be an integer in 1..128")
    frames = spec["frames"]
    require(
        isinstance(frames, list) and 2 <= len(frames) <= 128, "timing.json: expected 2..128 frame records"
    )
    for i, record in enumerate(frames):
        require(
            isinstance(record, dict) and isinstance(record.get("name"), str) and record["name"].strip(),
            f"Frame {i}: missing pose name",
        )
        ms = record.get("duration_ms")
        require(
            type(ms) is int and 10 <= ms <= 655350 and ms % 10 == 0,
            f"Frame {i}: GIF duration must be positive and exactly representable in 10 ms ticks",
        )
    durations = [frame["duration_ms"] for frame in frames]
    expected = {
        "scale": SCALE,
        "rows": math.ceil(len(frames) / columns),
        "frame_count": len(frames),
        "loop": True,
        "names": [frame["name"] for frame in frames],
        "durations_ms": durations,
        "encoded_durations_ms": durations,
        "total_ms": sum(durations),
    }
    for field, value in expected.items():
        require(field not in spec or spec[field] == value, f"timing.json: inconsistent {field}")
    allowed = spec.get("global_palette", spec.get("palette"))
    if allowed is not None:
        require(isinstance(allowed, list) and 1 <= len(allowed) <= 256, "Invalid declared palette length")
        require(
            all(isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in allowed),
            "Invalid declared RGB palette entry",
        )
        allowed = {int.from_bytes(bytes.fromhex(c[1:]), "little") for c in allowed}
    return spec, allowed, columns


def footprints(frame):
    """Estimate boot positions from low visible clusters on each side of the camera."""
    opaque = frame[:, :, 3] == 255
    rows = np.flatnonzero(opaque.any(axis=1))
    if not len(rows):
        return {side: {"confidence": "unobserved", "clusters": []} for side in ("left", "right")}
    # Discard most of the body. Feet can lift and cross; no joint locations are supplied.
    y0 = max(0, int(rows[-1]) - max(6, math.ceil((rows[-1] - rows[0] + 1) * 0.15)))
    band = frame[y0:]
    r, g, b = band[:, :, :3].astype(np.int16).transpose(2, 0, 1)
    # Ivory leather is bright and moderately warm; navy is dark and blue-biased.
    ivory = (r >= 130) & (g >= 110) & (b >= 76) & (r >= b + 5) & (g >= b) & (r - b <= 90)
    navy = (b >= r + 3) & (b >= g) & (r < 130) & (b - r <= 82)
    result = {}
    for side, offset, expected in (("left", 0, ivory), ("right", WIDTH // 2, navy)):
        stop = offset + WIDTH // 2
        low_alpha = opaque[y0:, offset:stop]
        xs = np.flatnonzero(low_alpha.any(axis=0))
        groups = np.split(xs, np.flatnonzero(np.diff(xs) > 1) + 1) if len(xs) else []
        clusters = []
        for group in groups:
            start, end = int(group[0]), int(group[-1]) + 1
            cut = low_alpha[:, start:end]
            if int(cut.sum()) < 6:
                continue
            matching = int((expected[:, offset + start : offset + end] & cut).sum())
            yy, xx = np.nonzero(cut)
            bottom = int(yy.max())
            base_x = xx[yy == bottom]
            clusters.append(
                {
                    "bottom_y": y0 + bottom,
                    "bottom_x_midpoint": round(offset + start + float(np.median(base_x)), 1),
                    "x_range": [offset + start, offset + end - 1],
                    "expected_color_cells": matching,
                    "visible_cells": len(yy),
                }
            )
        colored = [group for group in clusters if group["expected_color_cells"] >= 3]
        confidence = "color_supported" if len(colored) >= 2 else "limited" if clusters else "unobserved"
        result[side] = {
            "expected_boot": "ivory" if side == "left" else "navy",
            "confidence": confidence,
            "clusters": clusters,
        }
    return result


def verify(directory):
    base = Path(directory)
    findings = []
    metrics = {
        "frames": [],
        "boot_observations": [],
        "boot_scope": "Screen halves and lower visible color clusters. Occlusion and lifts can merge or hide shoes. These estimates do not identify planted feet or measure foot slip.",
    }

    def check(condition, text):
        if not condition:
            findings.append(text)

    try:
        spec, allowed, columns = read_timing(base / "timing.json")
        records = spec["frames"]
        count = len(records)
        rows = math.ceil(count / columns)
        atlas_size = WIDTH * columns, HEIGHT * rows
        actors = read_png(base / "fighters.png", atlas_size)
        scene = read_png(base / "scene.png", atlas_size)
        for i in range(count, rows * columns):
            for name, sheet in (("fighters", actors), ("scene", scene)):
                check(
                    not slot(sheet, i, columns)[:, :, 3].any(),
                    f"{name} slot {i}: nontransparent trailing padding",
                )

        global_actor, global_scene = set(), set()
        fingerprints, trimmed_poses = {}, {}
        with Image.open(base / "boxing.gif") as gif:
            require(
                gif.format == "GIF"
                and gif.size == (WIDTH * SCALE, HEIGHT * SCALE)
                and gif.n_frames == count
                and gif.info.get("loop") == 0,
                "boxing.gif: canvas, number of frames or loop metadata differs from schedule",
            )
            for i, record in enumerate(records):
                fighter, stage = slot(actors, i, columns), slot(scene, i, columns)
                alpha = fighter[:, :, 3]
                opaque = alpha == 255
                name = record["name"]
                check(
                    opaque.any() and (alpha == 0).any(),
                    f"Frame {i}: fighters require visible art and transparent background",
                )
                check(not ((alpha != 0) & (alpha != 255)).any(), f"Frame {i}: partial alpha in fighters")
                check(np.all(stage[:, :, 3] == 255), f"Frame {i}: occupied scene slot has nonopaque cells")
                check(
                    np.array_equal(fighter[opaque], stage[opaque]),
                    f"Frame {i}: opaque fighter artwork differs from scene",
                )
                # Differences hidden entirely below alpha zero cannot make a new pose.
                visible = fighter.copy()
                visible[alpha == 0] = 0
                pose_hash = hashlib.sha256(visible.tobytes()).hexdigest()
                if pose_hash in fingerprints:
                    findings.append(
                        f"Frame {i}: duplicate fighter drawing of frame {fingerprints[pose_hash]}"
                    )
                else:
                    fingerprints[pose_hash] = i
                    yy, xx = np.nonzero(opaque)
                    if len(xx):
                        crop = visible[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1]
                        signature = (crop.shape, hashlib.sha256(crop.tobytes()).digest())
                        if signature in trimmed_poses:
                            findings.append(
                                f"Frame {i}: translated duplicate of frame {trimmed_poses[signature]}"
                            )
                        trimmed_poses.setdefault(signature, i)
                actor_colors = set(np.unique(rgb_keys(fighter)[opaque]).tolist())
                scene_colors = set(np.unique(rgb_keys(stage)).tolist())
                global_actor.update(actor_colors)
                global_scene.update(scene_colors)
                scene_hash = hashlib.sha256(stage.tobytes()).hexdigest()
                slot_metadata = {
                    "index": i,
                    "origin": [(i % columns) * WIDTH, (i // columns) * HEIGHT],
                    "fighters_rgba_sha256": hashlib.sha256(fighter.tobytes()).hexdigest(),
                    "scene_rgba_sha256": scene_hash,
                }
                for field, value in slot_metadata.items():
                    check(field not in record or record[field] == value, f"Frame {i}: incorrect {field}")
                gif.seek(i)
                decoded = np.asarray(gif.convert("RGBA"))
                check(gif.info.get("duration") == record["duration_ms"], f"GIF frame {i}: duration differs")
                check(
                    np.all(decoded.reshape(HEIGHT, SCALE, WIDTH, SCALE, 4) == stage[:, None, :, None, :]),
                    f"GIF frame {i}: decoded content differs from exact 3x native cells",
                )
                metrics["frames"].append(
                    {
                        "index": i,
                        "name": name,
                        "duration_ms": record["duration_ms"],
                        "visible_fighter_colors": len(actor_colors),
                        "scene_colors": len(scene_colors),
                        "fighter_visible_sha256": pose_hash,
                        "scene_rgba_sha256": scene_hash,
                    }
                )
                metrics["boot_observations"].append({"frame": i, **footprints(fighter)})
        all_colors = global_scene | global_actor
        check(len(all_colors) <= 256, "Scene and visible fighters exceed the 256-color global RGB budget")
        if allowed is not None:
            check(all_colors <= allowed, "Colors outside the declared palette were decoded")
        if "poster_frame" in spec:
            poster_index = spec["poster_frame"]
            require(type(poster_index) is int and 0 <= poster_index < count, "Invalid poster_frame")
            chosen = slot(scene, poster_index, columns)
            poster = read_png(base / "poster.png", (WIDTH * SCALE, HEIGHT * SCALE))
            check(
                np.array_equal(read_png(base / "poster-native.png", (WIDTH, HEIGHT)), chosen),
                "Native poster differs",
            )
            check(
                np.all(poster.reshape(HEIGHT, SCALE, WIDTH, SCALE, 4) == chosen[:, None, :, None, :]),
                "Enlarged poster differs",
            )
            report = json.loads((base / "audit/report.json").read_bytes())
            profile = (base / "poster-profile.json").read_bytes()
            check(
                report["status"] == "pass"
                and report["metrics"]["uniform_rgba_cells"] == WIDTH * HEIGHT
                and report["provenance"]["source_sha256"]
                == hashlib.sha256((base / "poster.png").read_bytes()).hexdigest()
                and report["provenance"]["profile_sha256"] == hashlib.sha256(profile).hexdigest()
                and report["contract"] == json.loads(profile),
                "Poster audit or provenance differs",
            )
        metrics.update(
            frame_count=count,
            frame_size=[WIDTH, HEIGHT],
            scaled_gif_size=[WIDTH * SCALE, HEIGHT * SCALE],
            duration_ms=sum(r["duration_ms"] for r in records),
            atlas_columns=columns,
            atlas_rows=rows,
            trailing_slots=rows * columns - count,
            distinct_visible_poses=len(fingerprints),
            global_scene_colors=len(global_scene),
            global_fighter_colors=len(global_actor),
            global_visible_colors=len(all_colors),
            boot_frames_with_two_color_supported_clusters={
                side: sum(
                    row[side]["confidence"] == "color_supported" for row in metrics["boot_observations"]
                )
                for side in ("left", "right")
            },
        )
    except (OSError, KeyError, IndexError, ValueError, TypeError, AttributeError, EOFError) as error:
        findings.append(str(error))
    return {"status": "fail" if findings else "pass", "findings": findings, "metrics": metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_dir", type=Path)
    result = verify(parser.parse_args().asset_dir)
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result["status"] == "pass" else 2)
