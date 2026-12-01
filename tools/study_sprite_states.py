#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make and audit the same Meridian Post courier walking and signaling with a pennant."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

import study_sprite as courier

seq = courier.sequence
INKS = {"o": (111, 49, 62, 255), "r": (208, 82, 68, 255),
        "s": (247, 153, 98, 255), "p": (255, 222, 149, 255)}
PENNANT = ("poooooo", "orsssro", "orrror.", "orro...", "oro....", "oo.....")
ANGLES = (55, 28, -8, -50, -75, -54, -18, 21)
REVIEWS = {
    ("walk", "2339c80148b27937b79a129397377085f2c6482ed16fc156f8a1ccc3966496f8"):
        "The boots alternate beneath the teal cloak. The lowered coral pennant follows the near hand; "
        "the cap feather, map tube and compass remain legible above the moving legs.",
    ("signal", "3fe29ef8cc781840733806c0651b17785f6546bde204921b4b12b1e356db8b93"):
        "Both soles hold their places as the rod sweeps from knee height to the courier's cheek and lowers. "
        "The coral pennant points outward at the peak. The eye, cap and compass remain visible.",
}


def spec():
    doc = courier.contract()
    doc["description"] += " The courier carries a coral dispatch pennant on a short brass rod."
    doc["max_colors"] += len(INKS)
    doc["parts"]["pennant"] = {"description": "Coral pennant, pip and stitched hem",
                               "area_tolerance": 0, "min_shape_match": 1,
                               "min_color_overlap": 1, "min_design_match": 1}
    doc["landmarks"]["tip"] = {"description": "Bright pip on the upper corner of the pennant", "part": "pennant"}
    doc["states"]["walk"]["motion"]["tip"] = {"relative_to": "eye", "min_travel": 4, "max_speed": 25}
    still = {"min_travel": 0, "max_speed": 0}
    contact = [{"landmark": name, "frames": list(range(8)), "max_drift": 0, "ground_y": 59, "max_ground_error": 0}
               for name in ("near_toe", "far_toe")]
    doc["states"]["signal"] = {
        "intent": "Stand at double support and rotate the signal pennant from the lower right to temple height and back.",
        "poses": ["Ready, pennant lowered", "Begin the outward sweep", "Pass horizontal", "Raise the pennant",
                  "Reach the high signal", "Reverse at the wrist", "Sweep down", "Return toward ready"],
        "columns": 4, "loop": True, "durations_ms": [140, 90, 90, 100, 180, 100, 100, 120],
        "ground_line": {"y": 59, "max_error": 0}, "contacts": contact,
        "motion": {**{name: still for name in ("eye", "pin", "near_toe", "far_toe")},
                   "tip": {"relative_to": "eye", "min_travel": 22, "max_speed": 120}},
        "phase_checks": [{"id": "lift", "landmark": "tip", "operation": "delta", "axis": "y",
                          "frames": [0, 4], "minimum": -27, "maximum": -21}]}
    return doc


def frame(state, i):
    pose = i if state == "walk" else 0
    im = courier.draw_courier(pose)
    dx = (-2, -1, 0, 2, 3, 2, 0, -2)[pose]
    dy = (0, 1, 0, -1, 0, 1, 0, -1)[pose]
    x, y = 39 + dx, 40 + dy
    angle = math.radians(55 if state == "walk" else ANGLES[i])
    tx, ty = x + round(13*math.cos(angle)), y + round(13*math.sin(angle))
    draw = ImageDraw.Draw(im)
    draw.line((x, y, tx, ty), fill=courier.RGBA["leather"], width=3)
    draw.line((x, y, tx, ty), fill=courier.RGBA["brass"])
    draw.point((x, y), fill=courier.RGBA["copper"])
    for row, cells in enumerate(PENNANT):
        for col, token in enumerate(cells):
            if token != ".":
                draw.point((tx+col, ty+row), fill=INKS[token])
    return im


def sheet(state):
    im = Image.new("RGBA", (256, 128))
    for i in range(8):
        im.paste(frame(state, i), (64*(i % 4), 64*(i // 4)))
    return im


def observed(image):
    pixels = np.array(image.convert("RGBA"))
    banner = np.logical_or.reduce([np.all(pixels == color, axis=2) for color in INKS.values()])
    ys, xs = np.where(np.all(pixels == INKS["p"], axis=2))
    pixels[banner] = 0
    record = courier.observe(Image.fromarray(pixels))
    record["parts"]["pennant"] = {"visibility": "visible", "mask": courier.mask_runs(banner)} if banner.any() else None
    record["landmarks"]["tip"] = [int(xs[0]), int(ys[0])] if len(xs) == 1 else None
    return record


def observations(run):
    doc = seq.observation_template(run)
    doc["method"] = ("Decode each saved PNG and separate the pennant by four distinct inks. Read the gold tip "
                     "and both boot soles from pixels; use the courier's outfit and eye observer on the remaining inks.")
    with Image.open(run/"reference-native.png") as im:
        doc["reference"] = observed(im)
    for state, entry in doc["states"].items():
        with Image.open(run/"raw"/(state+".png")) as im:
            im = im.convert("RGBA")
        entry["frames"] = [observed(im.crop((x, y, x+64, y+64))) for y in (0, 64) for x in (0, 64, 128, 192)]
        note = REVIEWS.get((state, hashlib.sha256(im.tobytes()).hexdigest()))
        if note:
            entry["review"] = {"status": "accepted", "reviewer": "Codex visual inspection of exact native RGBA",
                               "observations": [note]}
    return doc


def run(out):
    out = Path(out)
    seq.project.require_empty_output(out, [])
    out.mkdir(parents=True, exist_ok=True)

    def event(stage, **values):
        with (out/"events.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(), "stage": stage, **values})+"\n")

    seq_run = out/"frozen"
    courier.write_json(out/"spec.json", spec())
    frame("walk", 0).save(out/"reference.png")
    frozen = seq.prepare(out/"spec.json", out/"reference.png", seq_run)
    event("freeze", contract=frozen["contract_sha256"], reference=seq.project.sha256(out/"reference.png"))
    reports = {}
    with TemporaryDirectory(prefix="meridian-states-") as temp:
        temp = Path(temp)
        for attempt, kind in (("control", "copied walking sheet as a stationary signal"), ("final", "authored wrist signal")):
            for state in (("walk", "signal") if attempt == "control" else ("signal",)):
                source_state = "walk" if attempt == "control" else state
                path = temp/(attempt+state+".png")
                sheet(source_state).save(path)
                entry = seq.import_image(seq_run, state, path, producer="Meridian Post indexed cell recipe",
                                         replace=attempt == "final")
                event("generate_import", attempt=attempt, state=state, source=entry["sha256"], method=kind)
            folder = out/attempt
            folder.mkdir()
            obs = folder/"observations.json"
            courier.write_json(obs, observations(seq_run))
            event("observe", attempt=attempt, sha256=seq.project.sha256(obs))
            report = seq.check(seq_run, temp/attempt, obs, preview_scale=4)
            reports[attempt] = report
            copyfile(temp/attempt/"report.json", folder/"report.json")
            copyfile(temp/attempt/"redraw-requests.json", folder/"redraw-requests.json")
            for state, data in report["states"].items():
                files = list(data["outputs"].values()) + [state+"/profile.json", state+"/pixel-audit/sheet/report.json"]
                for relative in files:
                    (folder/relative).parent.mkdir(parents=True, exist_ok=True)
                    copyfile(temp/attempt/relative, folder/relative)
            event("check", attempt=attempt, report=seq.project.sha256(folder/"report.json"),
                  status=report["status"], technical_status=report["technical_status"])
            if attempt == "control":
                codes = {i["code"] for i in report["issues"] if i.get("state") == "signal"}
                if not {"CONTACT_SLIDING", "PHASE_CONSTRAINT_FAILED", "REQUIRED_MOTION_MISSING"} <= codes:
                    raise ValueError("Copied walk did not trigger the frozen contact, lift and travel checks")
                event("diagnose", cause="Walking boots alternate support and carry a lowered flag.",
                      correction="Plant both boots and articulate the wrist to lift the pennant across its required height.")
    states = reports["final"]["states"]
    result = {"status": reports["final"]["status"], "contract": frozen["contract_sha256"],
              "reference_sha256": reports["final"]["reference_sha256"],
              "control": reports["control"]["technical_status"], "control_report": "control/report.json",
              "final_report": "final/report.json", "states": {
                  name: {"status": s["status"], "pixel_status": s["pixel_status"], "motion": s["motion"]["landmarks"]["tip"]["travel"],
                         "contact_drift": [c["drift"] for c in s["motion"]["contacts"]],
                         "ground": [f["ground_line"]["bottom_y"] for f in s["frames"]],
                         "min_identity_matches": {patch: min(f["identity_patches"][patch]["match"] for f in s["frames"])
                                                  for patch in s["frames"][0]["identity_patches"]},
                         "review": s["art_review"], "artifacts": {k: "final/"+v for k, v in s["outputs"].items()}} for name, s in states.items()}}
    event("finish", status=result["status"])
    courier.write_json(out/"result.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out-dir", type=Path, required=True)
    result = run(p.parse_args().out_dir)
    print(json.dumps({k: result[k] for k in ("status", "control", "contract")}))
    raise SystemExit(0 if result["status"] == "pass" else 2)
