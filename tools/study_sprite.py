#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Draw the Meridian Post courier and audit its eight-frame walk from decoded pixels."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pixelwright/scripts"))
import pixel_sequence as sequence

FRAME = 64
COLUMNS = 4
FRAMES = 8
SCALE = 4
FLOOR = 59
COLORS = {
    "ink": "#242336", "shadow": "#33324b", "violet": "#4b4260",
    "leg": "#595469", "leglight": "#858190", "cloak": "#274659",
    "ocean": "#315d6a", "teal": "#378282", "jade": "#63a68d", "mint": "#b0ceb1",
    "auburn": "#633e48", "rust": "#955047", "copper": "#bd7254",
    "skin": "#dd976c", "cheek": "#eaad7a", "sun": "#f5c98b", "eye": "#fdf1c6",
    "leather": "#65434a", "strap": "#976444", "brass": "#cca05e",
    "gold": "#efd189", "paper": "#e5b482", "paperlight": "#ffdfa1",
    "nearsole": "#42303d", "farsole": "#292b41",
    "dialrim": "#87523e", "dialgold": "#e9b564", "dialface": "#405967",
    "needle": "#ffe5aa",
}
RGBA = {name: tuple(bytes.fromhex(color[1:])) + (255,) for name, color in COLORS.items()}
POSES = (
    "Near boot lands in front; the far toe finishes support.",
    "Near knee loads; far heel lifts.",
    "Far boot passes beneath the cape.",
    "Far leg extends; near boot leaves behind the hips.",
    "Far foot lands in front; the near toe finishes support.",
    "Far knee loads; near heel lifts.",
    "Near boot passes beneath the cape.",
    "Near leg extends before stepping back into frame zero.",
)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


class Ink:
    def __init__(self, image, offset=(0, 0)):
        self.draw = ImageDraw.Draw(image)
        self.dx, self.dy = offset

    def points(self, points):
        return [(x + self.dx, y + self.dy) for x, y in points]

    def polygon(self, color, *points):
        self.draw.polygon(self.points(points), fill=RGBA[color])

    def line(self, color, *points, width=1):
        self.draw.line(self.points(points), fill=RGBA[color], width=width)

    def dot(self, color, x, y):
        self.draw.point((x + self.dx, y + self.dy), fill=RGBA[color])


def draw_leg(image, phase, near, bob, slip, open_passing_pose):
    # Side view. Stance shifts by three cells per frame as the actor moves right.
    toe_x = (40, 37, 34, 31, 28, 28, 33, 38)[phase] + slip[0]
    if open_passing_pose and not near and phase in (6, 7):
        toe_x -= 4 if phase == 6 else 2
    sole_y = FLOOR - (0, 0, 0, 0, 0, 4, 7, 4)[phase] + slip[1]
    hip_x = 31 if near else 29
    knee_x = (36, 35, 34, 32, 31, 34, 39, 40)[phase] - (0 if near else 1)
    knee_y = (49, 50, 50, 50, 49, 49, 48, 47)[phase] + bob
    boot_x, boot_y = toe_x - 4, sole_y - 4
    c = Ink(image)
    c.line("ink", (hip_x, 39+bob), (knee_x, knee_y), (boot_x, boot_y), width=5)
    c.line("violet" if near else "shadow", (hip_x, 40+bob), (knee_x, knee_y),
           (boot_x, boot_y), width=3)
    c.line("leglight" if near else "leg", (knee_x+1, knee_y-3), (knee_x+1, knee_y))
    b = Ink(image, (toe_x, sole_y))
    b.polygon("ink", (-6, -6), (-2, -6), (-2, -3), (0, -2), (1, -1), (1, 0), (-6, 0))
    b.polygon("leather" if near else "shadow", (-5, -5), (-3, -5), (-3, -3), (-1, -2), (0, -1), (-5, -1))
    b.line("brass" if near else "leg", (-5, -5), (-3, -5))
    b.line("copper" if near else "violet", (-5, -3), (-3, -3))
    b.line("nearsole" if near else "farsole", (-5, 0), (0, 0))


def draw_courier(frame, slip=(0, 0), misprint=False, open_passing_pose=True):
    image = Image.new("RGBA", (FRAME, FRAME))
    bob = (0, 1, 0, -1, 0, 1, 0, -1)[frame]
    sway = (0, 0, 1, 1, 0, 0, -1, -1)[frame]
    draw_leg(image, (frame+4) % FRAMES, False, bob, (0, 0), open_passing_pose)
    draw_leg(image, frame, True, bob, slip, open_passing_pose)
    c = Ink(image, (0, bob))
    # Backlit map tube and brass end caps project beyond the trailing cape.
    c.line("ink", (13, 23), (25, 45), width=8)
    c.line("strap", (13, 23), (25, 45), width=6)
    c.line("paper", (12, 24), (24, 46), width=3)
    c.line("paperlight", (11, 23), (22, 43))
    c.polygon("ink", (8, 22), (13, 19), (16, 20), (17, 24), (11, 27), (9, 26))
    c.polygon("brass", (9, 22), (14, 20), (15, 21), (15, 23), (11, 25), (10, 25))
    c.line("paperlight", (10, 22), (13, 21))
    c.line("leather", (12, 24), (15, 22))
    # Coat tails are one continuous silhouette; only their loose tips trail.
    c.polygon("ink", (23, 28), (35, 28), (39, 35), (39, 43), (43, 47),
              (38, 48), (34, 46), (31, 50), (23, 48), (19+sway, 50),
              (13+sway, 47), (16+sway, 43), (17, 36))
    c.polygon("cloak", (23, 30), (35, 30), (37, 35), (38, 44), (41, 46),
              (38, 46), (34, 44), (31, 48), (23, 46), (19+sway, 48),
              (15+sway, 46), (18, 41))
    c.polygon("ocean", (24, 30), (29, 31), (29, 37), (22, 45), (18+sway, 47), (17, 46))
    c.polygon("teal", (25, 31), (27, 31), (25, 37), (20, 43), (19, 43))
    c.polygon("teal", (32, 32), (35, 34), (36, 42), (32, 46), (30, 47), (31, 41))
    c.line("jade", (16+sway, 46), (19+sway, 47), (22, 45))
    c.line("brass", (23, 46), (30, 48), (32, 46))
    c.line("jade", (37, 44), (39, 46))
    # Leather dispatch pouch; buckle flashes on the forward side.
    c.line("strap", (29, 29), (20, 40), width=3)
    c.polygon("ink", (17, 37), (24, 38), (25, 42), (23, 46), (16, 45), (15, 43))
    c.polygon("strap", (17, 39), (23, 39), (23, 43), (21, 45), (17, 44))
    c.line("leather", (16, 40), (20, 42), (24, 40))
    c.line("brass", (18, 39), (21, 39))
    c.dot("gold", 20, 42)
    # Face framed by a sideburn, ear, nose and collar; the eye is a unique color.
    c.polygon("ink", (23, 15), (36, 14), (40, 18), (40, 21), (43, 23),
              (43, 25), (40, 25), (39, 28), (35, 29), (34, 32), (27, 31), (24, 28), (21, 26))
    c.polygon("rust", (22, 17), (36, 16), (38, 20), (33, 27), (28, 30), (23, 27), (21, 24))
    c.polygon("skin", (31, 18), (38, 18), (39, 21), (41, 23), (42, 24),
              (38, 24), (38, 27), (34, 28), (30, 25))
    c.polygon("cheek", (34, 20), (37, 20), (39, 23), (37, 24), (37, 26), (34, 26), (32, 24))
    c.line("sun", (39, 22), (41, 24))
    c.line("ink", (36, 21), (38, 21))
    c.dot("eye", 37, 21)
    c.dot("skin", 38, 23)
    c.line("auburn", (36, 26), (38, 26))
    c.polygon("auburn", (22, 20), (31, 18), (32, 20), (29, 23), (29, 27), (27, 25), (26, 29), (23, 25), (21, 26))
    c.line("copper", (23, 21), (27, 20))
    c.line("rust", (23, 23), (25, 25))
    c.line("skin", (29, 22), (30, 22), (30, 24))
    # Asymmetric velvet cap, rolled band, trailing kingfisher feather.
    c.polygon("ink", (19, 17), (22, 11), (28, 8), (34, 8), (38, 11),
              (39, 15), (44, 16), (45, 18), (41, 20), (35, 19), (29, 18),
              (23, 20), (19, 20), (16, 19))
    c.polygon("cloak", (19, 17), (23, 12), (28, 10), (34, 9), (37, 12),
              (38, 15), (43, 17), (41, 18), (33, 17), (28, 17), (22, 19), (18, 18))
    c.polygon("teal", (22, 16), (25, 12), (29, 10), (34, 10), (36, 12),
              (31, 12), (29, 15), (25, 16))
    c.line("jade", (27, 12), (30, 11), (33, 11))
    c.line("brass", (23, 17), (29, 15), (35, 15), (38, 16), width=2)
    c.line("gold", (30, 15), (34, 15))
    c.polygon("ink", (23, 17), (18, 15), (16, 12), (12, 11), (10, 7), (14, 8),
              (12, 4), (17, 6), (21, 9), (22, 12), (24, 14))
    c.polygon("teal", (23, 16), (18, 14), (16, 11), (13, 10), (12, 8), (16, 10),
              (14, 6), (18, 8), (20, 10), (22, 14))
    c.line("mint", (15, 7), (18, 9), (20, 12))
    c.line("jade", (15, 10), (18, 12))
    c.dot("gold", 23, 16)
    # A broad neckerchief in a warmer hue separates head from cape.
    c.polygon("ink", (24, 27), (28, 28), (34, 28), (36, 30), (33, 33),
              (28, 32), (23, 34), (21, 32))
    c.polygon("rust", (24, 28), (28, 29), (34, 29), (34, 30), (31, 32),
              (27, 31), (23, 33), (22, 32))
    c.line("copper", (24, 29), (28, 30), (31, 30))
    # The visible forearm counters the lead boot. The dial stays on the cape.
    fore = (-2, -1, 0, 2, 3, 2, 0, -2)[frame]
    c.line("ink", (34, 31), (37, 37), (39+fore, 40), width=5)
    c.line("ocean", (34, 32), (37, 37), (39+fore, 39), width=3)
    c.line("jade", (35, 32), (37, 35))
    c.line("brass", (37+fore, 39), (39+fore, 37), width=2)
    c.line("leather", (39+fore, 40), (40+fore, 40), width=2)
    c.dot("copper", 40+fore, 39)
    dial = ("..rrr..", ".rgggr.", "rgffngr", "rgfnfgr", "rgnffgr", ".rgggr.", "..rrr..")
    inks = {"r": "dialrim", "g": "dialgold", "f": "dialface", "n": "needle"}
    for i, row in enumerate(dial):
        for j, token in enumerate(row):
            if token != ".":
                # The challenge reverses the diagonal needle but preserves its center and palette.
                x = 6-j if misprint else j
                c.dot(inks[token], 26+x, 32+i)
    return image


def contract():
    def part(description, area, shape, colors, design):
        return {"description": description, "area_tolerance": area, "min_shape_match": shape,
                "min_color_overlap": colors, "min_design_match": design}

    def foot_contact(landmark, frames):
        return {"landmark": landmark, "frames": frames, "max_drift": 0,
                "ground_y": FLOOR, "max_ground_error": 0}

    def clearance(foot, at):
        return {"id": foot + "_clearance", "landmark": foot, "axis": "y", "operation": "position",
                "frames": [at], "minimum": FLOOR-8, "maximum": FLOOR-5}

    parts = {
        "head": part("Cap, upper map tube, feather, hair and face above the jaw", 0, 1, 1, 1),
        "gear": part("Articulated body, uniform, gear, arms and legs below the jaw", .24, .55, .75, .40),
        "compass": part("Brass dial rim, inset and cream needle", 0, 1, 1, 1),
        "near_sole": part("Warm brown outsole contact strip on the near boot", 0, 1, 1, 1),
        "far_sole": part("Cool charcoal outsole contact strip on the far boot", 0, 1, 1, 1),
    }
    landmarks = {key: {"description": desc, "part": owner} for key, desc, owner in (
        ("eye", "Single pale glint in the visible eye", "head"),
        ("pin", "Center of the chest-mounted compass", "compass"),
        ("near_toe", "Leading end of the near outsole", "near_sole"),
        ("far_toe", "Leading end of the far outsole", "far_sole"),
    )}
    state = {
        "intent": "Eight-frame rightward march on one floor, each sole planted over half a cycle.",
        "poses": list(POSES), "columns": COLUMNS, "loop": True, "durations_ms": [100]*FRAMES,
        "root_offsets": [[3*i, 0] for i in range(FRAMES)], "cycle_offset": [24, 0],
        "contacts": [foot_contact("near_toe", [0, 1, 2, 3, 4]), foot_contact("far_toe", [4, 5, 6, 7, 0])],
        "ground_line": {"y": FLOOR, "max_error": 0},
        "motion": {"eye": {"min_travel": 2, "max_speed": 11},
                   "pin": {"relative_to": "eye", "min_travel": 0, "max_speed": 0}},
        "phase_checks": [clearance("far_toe", 2), clearance("near_toe", 6)],
    }
    for foot in ("near_toe", "far_toe"):
        state["motion"][foot] = {"min_travel": 12, "max_speed": 85, "max_acceleration": 1100}
    return {"schema_version": 1, "name": "Meridian Post", "frame_size": "64x64", "scale": SCALE,
            "description": "A kingfisher-feathered map courier in a teal coat, brass compass and leather boots.",
            "max_colors": len(RGBA), "derivation": {"mode": "strict"},
            "limits": {"edge_margin": 2, "area_ratio": [.88, 1.12], "color_distance": 0, "max_bad_color_fraction": 0},
            "parts": parts, "landmarks": landmarks, "states": {"walk": state},
            "identity_patches": {
                "compass_needle": {"landmark": "pin", "offset": [-2, -2], "size": [5, 5], "min_match": 1},
                "eye_and_nose": {"landmark": "eye", "offset": [-2, -2], "size": [5, 5], "min_match": 1},
            }}


def mask_runs(mask):
    runs = []
    for y, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(np.pad(row, (1, 1)))).tolist()
        runs.extend([y, a, b] for a, b in zip(edges[::2], edges[1::2]))
    return runs


def observe(image):
    """Only reads decoded native color clusters; the drawing's pose tables are never input."""
    cells = np.asarray(image)
    visible = cells[:, :, 3] != 0

    def mask(*names):
        return np.logical_or.reduce([np.all(cells == RGBA[name], axis=2) for name in names])

    eye_y, eye_x = np.where(mask("eye"))
    eye = [int(eye_x[0]), int(eye_y[0])] if len(eye_x) == 1 else None
    compass = mask("dialrim", "dialgold", "dialface", "needle")
    ys, xs = np.where(compass)
    pin = [int((xs.min()+xs.max())//2), int((ys.min()+ys.max())//2)] if xs.size else None
    head = visible & (np.arange(FRAME)[:, None] <= eye[1]+5) if eye else np.zeros_like(visible)
    masks = {"head": head, "compass": compass, "near_sole": mask("nearsole"), "far_sole": mask("farsole")}
    masks["gear"] = visible & ~np.logical_or.reduce(list(masks.values()))
    marks = {"eye": eye, "pin": pin}
    for prefix in ("near", "far"):
        ys, xs = np.where(masks[prefix + "_sole"])
        # A partial sole has no reliable leading endpoint. Refuse to infer the hidden cells.
        readable = len(xs) == 6 and np.ptp(ys) == 0 and np.ptp(xs) == 5
        marks[prefix+"_toe"] = [int(xs.max()), int(ys.max())] if readable else None
    return {"parts": {name: {"visibility": "visible", "mask": mask_runs(v)} if v.any() else None
                      for name, v in masks.items()}, "landmarks": marks}


def sheet(*, open_passing_pose=True, slip_frame=None, wrong_pin_frame=None, slip_dx=2):
    canvas = Image.new("RGBA", (FRAME*COLUMNS, FRAME*2))
    for i in range(FRAMES):
        frame = draw_courier(i, slip=(slip_dx, -2) if i == slip_frame else (0, 0),
                             misprint=i == wrong_pin_frame, open_passing_pose=open_passing_pose)
        canvas.paste(frame, (FRAME*(i % COLUMNS), FRAME*(i // COLUMNS)))
    return canvas


def observe_run(run_dir, path, known_reviews):
    result = sequence.observation_template(run_dir)
    result["method"] = ("Decode the saved native RGBA. Find the eye glint, four compass colors and each outsole "
                        "using their assigned inks. Split head and moving attire below the glint. A hidden "
                        "outsole endpoint is unobserved; measurements have one logical cell of resolution.")
    with Image.open(run_dir/"reference-native.png") as source:
        result["reference"] = observe(source.convert("RGBA"))
    with Image.open(run_dir/"raw/walk.png") as raw:
        pixels = raw.convert("RGBA")
    state = result["states"]["walk"]
    state["frames"] = []
    for i in range(FRAMES):
        x, y = FRAME*(i % COLUMNS), FRAME*(i // COLUMNS)
        state["frames"].append(observe(pixels.crop((x, y, x+FRAME, y+FRAME))))
    visual = known_reviews.get(hashlib.sha256(pixels.tobytes()).hexdigest())
    if visual:
        state["review"] = {"status": visual[0], "reviewer": "Codex visual inspection of this exact RGBA sheet",
                           "observations": [visual[1]]}
    write_json(path, result)


# Reviews are bound to decoded pixels. Changing the artwork requires viewing it again.
REVIEWS = {
    "dd9312300b0695a45f75a7b9f0eac81b5dd37d423fdd2a7af4f2e57f314e85f4": (
        "changes_needed", "The warm and cool boots alternate under the teal cape. In frame 2 the dark "
        "passing sole blends into the near shin; its leading end disappears."),
    "3d1b06c92e555d3cfccfdfd64ad09ad172914afe8f04a94ec4483adeeff53930": (
        "accepted", "The redrawn dark passing boot now clears the near shin. The feather, rolled map, "
        "brass dial and face read consistently across the two rows. The cape bobs with the load; "
        "the near arm counters the leading boot. Both heels share a floor at the double-support poses."),
}


def _produce(out_dir: Path, seed: int, archive=None):
    """While replaying, measure the retained inputs after comparing them to the authored recipe."""
    out = Path(out_dir).resolve()
    sequence.project.require_empty_output(out, [])
    out.mkdir(parents=True, exist_ok=True)
    run_dir = out/"frozen"
    events_path = out/"events.jsonl"
    events_path.touch(exist_ok=False)
    events = 0

    def event(stage, **details):
        nonlocal events
        events += 1
        with events_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"index": events, "utc": datetime.now(timezone.utc).isoformat(), "stage": stage, **details}, allow_nan=False) + "\n")

    attempts = []
    result = {"status": "fail", "seed": seed, "attempts": attempts, "artifacts": {"events": "events.jsonl"},
              "measurements": {}}

    def finish(message):
        result["explanation"] = message
        event("finish", status=result["status"], message=message)
        write_json(out/"result.json", result)
        return result

    def input_path(path):
        if archive is None:
            return path
        relative = path.relative_to(out)
        retained = archive / relative
        if sequence.project.sha256(path) != sequence.project.sha256(retained):
            raise ValueError(f"{relative}: retained input differs from the independent replay")
        return retained

    result["source_sha256"] = {p.name: sequence.project.sha256(p) for p in (
        Path(__file__), Path(sequence.__file__), Path(sequence.sprite.__file__), Path(sequence.qa.__file__))}
    write_json(out/"spec.json", contract())
    draw_courier(0).save(out/"selected-design.png")
    prepared = sequence.prepare(input_path(out/"spec.json"), input_path(out/"selected-design.png"), run_dir)
    event("freeze", seed=seed, contract_sha256=prepared["contract_sha256"], reference="selected-design.png")
    result["artifacts"]["contract"] = "frozen/contract.json"
    result["artifacts"]["reference"] = "selected-design.png"

    def audit(tag, kind, **drawing):
        folder = out/tag
        folder.mkdir()
        raw = folder/"source.png"
        event("generate", attempt=tag, kind=kind, parameters=drawing)
        sheet(**drawing).save(raw)
        entry = sequence.import_image(run_dir, "walk", input_path(raw), replace=bool(attempts),
                                      producer="Meridian Post indexed-cell authoring recipe")
        event("import", attempt=tag, source_sha256=entry["sha256"], contract_sha256=entry["contract_sha256"])
        observed = folder/"observations.json"
        observe_run(run_dir, observed, REVIEWS)
        event("observe", attempt=tag, observations_sha256=sequence.project.sha256(observed))
        report = sequence.check(run_dir, folder/"audit", input_path(observed), preview_scale=SCALE)
        event("check", attempt=tag, status=report["status"], technical_status=report["technical_status"],
              report_sha256=sequence.project.sha256(folder/"audit/report.json"))
        codes = sorted({i["code"] for i in report["issues"]})
        attempt = {"id": tag, "kind": kind, "status": report["status"], "technical_status": report["technical_status"],
                   "source": tag+"/source.png", "source_sha256": entry["sha256"], "observations": tag+"/observations.json",
                   "report": tag+"/audit/report.json", "issue_codes": codes}
        attempts.append(attempt)
        return report, attempt

    draft, attempt = audit("draft", "first authored pose", open_passing_pose=False)
    if not any(i["code"] == "PART_SIZE_CHANGED" and i.get("part") == "far_sole" and i.get("frame") == 2
               for i in draft["issues"]):
        return finish("The first passing pose should have exposed an occluded outsole; inspect the draft audit.")
    reason = ("Frame 2 shows two of the far sole's six cells. The near shin crosses the leading end. "
              "Move the far passing boot four cells rearward and move its next swing sample two cells rearward.")
    attempt["diagnosis"] = reason
    event("diagnose_and_redraw", attempt="draft", reason=reason)

    rng = random.Random(seed)
    slip_frame = rng.choice((1, 2, 3))
    pin_frame = rng.choice([i for i in range(FRAMES) if i != slip_frame])
    shift = rng.choice((-2, 2))
    # Deliberate challenge on the revised pose: separate those findings from the real draft defect.
    control, probe = audit("control", "seeded negative control on the revised pose", slip_frame=slip_frame,
                           wrong_pin_frame=pin_frame, slip_dx=shift)
    issues = control["issues"]
    detected = (any(i["code"] == "IDENTITY_PATCH_CHANGED" and i.get("frame") == pin_frame for i in issues)
                and any(i["code"] == "CONTACT_SLIDING" and i.get("landmark") == "near_toe" for i in issues)
                and any(i["code"] == "GROUND_LINE_MISMATCH" and i.get("frame") == slip_frame for i in issues))
    probe["injections"] = {"near_foot_frame": slip_frame, "offset": [shift, -2], "compass_frame": pin_frame}
    probe["all_injected_faults_detected"] = detected
    if not detected or control["technical_status"] != "fail":
        return finish("The seeded altered compass, misplaced sole or lost floor contact escaped detection.")
    event("diagnose_control", injections=probe["injections"], caught=detected,
          repair="Restore the six-cell sole trajectory and original diagonal compass needle from the selected design.")

    final, _ = audit("redraw", "redraw with the original palette and frozen contract")
    state = final["states"]["walk"]
    for name, path in state["outputs"].items():
        result["artifacts"][name] = "redraw/audit/"+path
    result["artifacts"]["report"] = "redraw/audit/report.json"
    if final["status"] != "pass":
        return finish("The redrawn candidate still requires attention. See its exact report and redraw requests.")
    result["measurements"] = {
        "frame_size": [FRAME, FRAME], "scale": SCALE, "frames": FRAMES,
        "durations_ms": [100]*FRAMES, "loop_duration_ms": 800,
        "palette_colors_visible": len(sequence.read_json(run_dir/"contract.json")["palette"]),
        "ground_y_per_frame": [f["ground_line"]["bottom_y"] for f in state["frames"]],
        "foot_contacts": state["motion"]["contacts"],
        "min_identity_match": {name: min(f["identity_patches"][name]["match"] for f in state["frames"])
                               for name in state["frames"][0]["identity_patches"]},
        "visual_review": state["art_review"],
    }
    result["status"] = "pass"
    return finish("The revised courier passed the frozen walk contract, with both seeded control defects detected.")


def _journal(path):
    rows = []
    previous = None
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        event = json.loads(line)
        timestamp = datetime.fromisoformat(event.pop("utc"))
        if (event["index"] != index or timestamp.utcoffset() != timezone.utc.utcoffset(None)
                or (previous is not None and timestamp < previous)):
            raise ValueError(f"events.jsonl: invalid event order or UTC timestamp at row {index}")
        previous = timestamp
        rows.append(event)
    if not rows or rows[0]["stage"] != "freeze" or type(rows[0]["seed"]) is not int:
        raise ValueError("events.jsonl: missing initial frozen seed")
    return rows


def _inventory(base):
    """Compare every export and report, normalizing only sequence archive UUIDs."""
    paths = list(base.rglob("*"))
    for path in paths:
        if path.is_symlink():
            raise ValueError(f"Unexpected link in sprite evidence: {path.relative_to(base)}")
    frozen = base / "frozen"
    _, _, manifest = sequence.load_run(frozen)
    history = manifest["states"]["walk"]["history"]
    if len(history) != 2:
        raise ValueError("frozen/run.json: expected both previous originals")
    aliases = {}
    for i, item in enumerate(history):
        name = item["path"]
        if name in aliases or not re.fullmatch(r"history/walk/[a-f0-9]{32}", name):
            raise ValueError("frozen/run.json: invalid or repeated history folder")
        aliases[name] = f"history/walk/attempt-{i}"

    def normalize_history(entries):
        return [{**entry, "path": aliases[entry["path"]]} for entry in entries]

    result = {}
    for path in paths:
        if not path.is_file():
            continue
        name = path.relative_to(base).as_posix()
        if name in ("events.jsonl", "verification.json"):
            continue
        if name.startswith("frozen/history/"):
            folder = path.parent.relative_to(frozen).as_posix()
            name = f"frozen/{aliases[folder]}/{path.name}"
        if name == "frozen/run.json":
            state = manifest["states"]["walk"]
            state["history"] = normalize_history(state["history"])
            result[name] = sequence.digest(sequence.json_bytes(manifest))
        elif name.endswith("/generation.json"):
            generation = sequence.read_json(path)
            generation["history"] = normalize_history(generation["history"])
            result[name] = sequence.digest(sequence.json_bytes(generation))
        else:
            result[name] = sequence.project.sha256(path)
    return result


def verify(out_dir: Path) -> dict:
    """Replay archived PNGs and annotations without modifying the supplied evidence."""
    base = Path(out_dir).resolve()
    proof = {"status": "fail", "checked_attempts": 0, "checked_frames": 0, "checked_events": 0,
             "checked_files": 0, "findings": []}
    try:
        actual = _inventory(base)
        rows = _journal(base / "events.jsonl")
        with TemporaryDirectory(prefix="pixelwright-sprite-replay-") as tmp:
            replay = Path(tmp)
            result = _produce(replay, rows[0]["seed"], archive=base)
            if result["status"] != "pass" or [s["technical_status"] for s in result["attempts"]] != ["fail", "fail", "pass"]:
                raise ValueError("Independent replay did not reject the draft and control and accept the redraw")
            if rows != _journal(replay / "events.jsonl"):
                raise ValueError("events.jsonl: stages, diagnoses, seed, hashes or outcomes differ from replay")
            expected = _inventory(replay)
            for name in sorted(expected.keys() | actual.keys()):
                if actual.get(name) != expected.get(name):
                    raise ValueError(f"{name}: missing, unexpected or different from the measured replay")
        proof.update(status="pass", checked_attempts=len(result["attempts"]), checked_frames=len(result["attempts"])*FRAMES,
                     checked_events=len(rows), checked_files=len(actual)+1)
        saved = base / "verification.json"
        if saved.exists() and sequence.read_json(saved) != proof:
            raise ValueError("verification.json: recorded verification differs from the fresh replay")
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError) as error:
        proof["status"] = "fail"
        proof["findings"].append(str(error))
    return proof


def run(out_dir: Path, seed: int):
    """Produce and verify the study in a fresh directory, preserving failed attempts."""
    result = _produce(out_dir, seed)
    if result["status"] == "pass":
        proof = verify(out_dir)
        write_json(Path(out_dir) / "verification.json", proof)
        if proof["status"] != "pass":
            result["status"] = "fail"
            result["explanation"] = "Offline evidence replay failed: " + "; ".join(proof["findings"])
            write_json(Path(out_dir) / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261201)
    parser.add_argument("--verify", action="store_true", help="Check a retained study without modifying it")
    args = parser.parse_args()
    if args.verify:
        proof = verify(args.out_dir)
        print(json.dumps(proof))
        return 0 if proof["status"] == "pass" else 2
    result = run(args.out_dir, args.seed)
    print(json.dumps({"status": result["status"], "report": str(args.out_dir/"result.json")}))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
