#!/usr/bin/env python3
"""Exercise the indexed builder and strict profile CLI against seeded, frozen contracts."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, Path as ZipPath, ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "pixelwright" / "scripts"
FAMILIES = (
    "cropped_column", "rectangular_cells", "wrong_square_scale", "split_allowed_cell",
    "outside_palette", "over_budget", "binary_partial", "opaque_hole",
    "hidden_rgb_exact", "hidden_rgb_visible",
)
SCALES = (2, 3, 4, 5, 7, 8, 11)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def append_line(stream, value):
    stream.write(json.dumps(value, separators=(",", ":")) + "\n")
    stream.flush()


def rgba(color):
    return tuple(bytes.fromhex(color[1:]))


def contract(rng, index, family, scale):
    # Stratify shapes before sampling dimensions. Long one-cell strips exercise edge logic.
    short, long = rng.randint(4, 12), rng.randint(16, 35)
    sizes = ((short, long), (long, short), (long, long), (1, long), (long, 1),
             (rng.randint(24, 40), rng.randint(21, 32)))
    width, height = sizes[index % len(sizes)]
    alpha = rng.choice(("opaque", "binary", "any"))
    hidden = rng.choice(("exact", "visible"))
    if family.startswith("hidden_rgb"):
        alpha = "binary"
        hidden = family.removeprefix("hidden_rgb_")
    elif family == "opaque_hole":
        alpha = "opaque"
    elif family == "binary_partial":
        alpha = "binary"

    # Reserve at least two visible colors and a repeated opaque cell for the controls.
    ncolors = rng.randint(3, min(48, width * height // 3))
    colors = []
    while len(colors) < ncolors + 1:
        value = rng.randrange(1, 1 << 24)
        rgb = f"#{value:06X}"
        if rgb not in colors:
            colors.append(rgb)
    spare = colors.pop() + "FF"
    colors = [c + "FF" for c in colors]
    if alpha != "opaque":
        colors[0] = "#00000000"
    if alpha == "any":
        colors[2] = colors[2][:7] + f"{rng.randint(1, 254):02X}"
    tokens = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijkl")[:ncolors]
    palette = dict(zip(tokens, colors, strict=True))
    cells = tokens * 2 + rng.choices(tokens, k=width * height - 2 * ncolors)
    rng.shuffle(cells)
    rows = ["".join(cells[y * width:(y + 1) * width]) for y in range(height)]
    profile = {"schema_version": 1, "name": f"Generated contract {index + 1}",
               "logical_size": f"{width}x{height}", "scale": scale, "alpha": alpha,
               "transparent_rgb": hidden, "max_colors": ncolors - int(alpha != "opaque"),
               "allowed_palette": colors.copy()}
    if family == "outside_palette":
        profile["max_colors"] += 1
    elif family == "over_budget":
        profile["allowed_palette"].append(spare)
    elif family == "binary_partial":
        profile["allowed_palette"].append(colors[1][:7] + "80")
    elif family == "opaque_hole":
        profile["allowed_palette"].append("#00000000")
    spec = {"schema_version": 1, "scale": scale, "palette": palette, "rows": rows}
    return spec, profile, spare


def mutate(source, dest, family, spec, spare, rng):
    """One controlled export fault. Its location and mechanism remain in the case record."""
    with Image.open(source) as original:
        image = original.convert("RGBA")
    scale, rows = spec["scale"], spec["rows"]
    width, height = len(rows[0]), len(rows)
    if family in ("cropped_column", "rectangular_cells", "wrong_square_scale"):
        if family == "cropped_column":
            image = image.crop((0, 0, image.width - 1, image.height))
            cause = "One physical column was cropped after export."
        else:
            new_y = scale + int(family == "wrong_square_scale")
            image = image.resize((width * (scale + 1), height * new_y), Image.Resampling.NEAREST)
            cause = f"The exporter used factors {scale + 1} by {new_y} instead of {scale}."
        evidence = {"observed_size": list(image.size), "cause": cause}
    else:
        colors = list(spec["palette"].values())
        token = "0" if family.startswith("hidden_rgb") else "1"
        matches = [(x, y) for y, row in enumerate(rows) for x, t in enumerate(row) if t == token]
        x, y = rng.choice(matches)
        if family == "split_allowed_cell":
            x, y = width - 1, height - 1
            old = image.getpixel((x * scale, y * scale))
            new = next(rgba(c) for c in colors if rgba(c) != old)
            cause = "The final physical sample was stamped with a different legal palette entry."
        elif family.startswith("hidden_rgb"):
            new, cause = (125, 38, 71, 0), "One alpha-zero sample retained nonzero RGB."
        elif family == "binary_partial":
            new, cause = rgba(colors[1])[:3] + (128,), "An entire opaque cell was exported at half opacity."
        elif family == "opaque_hole":
            new, cause = (0, 0, 0, 0), "A cell in the opaque-only export was erased."
        else:
            new = rgba(spare)
            cause = ("An extra permitted RGB exceeded the visible-color budget." if family == "over_budget"
                     else "An entire cell was recolored with an unlisted opaque color.")
        box = (x * scale, y * scale, (x + 1) * scale, (y + 1) * scale)
        if family.startswith("hidden_rgb") or family == "split_allowed_cell":
            image.putpixel((box[2] - 1, box[3] - 1), new)
        else:
            image.paste(new, box)
        evidence = {"logical_cell": [x, y], "rgba_written": list(new), "cause": cause}
    image.save(dest)
    return evidence


def expected_codes(family, width):
    grid = {"NON_SOLID_GRID_CELLS", "OFF_GRID_PIXELS"}
    codes = {
        "cropped_column": {"RENDER_SIZE_MISMATCH", "NON_SQUARE_CELL" if width == 1 else "NON_INTEGER_PIXEL_SCALE"},
        "rectangular_cells": {"RENDER_SIZE_MISMATCH", "NON_SQUARE_CELL"},
        "wrong_square_scale": {"RENDER_SIZE_MISMATCH"}, "split_allowed_cell": grid,
        "outside_palette": {"COLOR_OUTSIDE_ALLOWED_PALETTE"}, "over_budget": {"PALETTE_OVER_BUDGET"},
        "binary_partial": {"PARTIAL_ALPHA"}, "opaque_hole": {"NON_OPAQUE_ALPHA"},
        "hidden_rgb_exact": grid | {"COLOR_OUTSIDE_ALLOWED_PALETTE"}, "hidden_rgb_visible": set(),
    }
    return sorted(codes[family])


def oracle(path, profile):
    """Decode with Pillow, then check every cell and sample in plain Python (no project QA calls)."""
    w, h = map(int, profile["logical_size"].split("x"))
    scale = profile["scale"]
    with Image.open(path) as png:
        image = png.convert("RGBA")
    iw, ih = image.size
    fatal = []
    measured = {}
    if (iw, ih) != (w * scale, h * scale):
        fatal.append("RENDER_SIZE_MISMATCH")
        if iw < w or ih < h or iw % w or ih % h:
            fatal.append("NON_INTEGER_PIXEL_SCALE")
        elif iw // w != ih // h:
            fatal.append("NON_SQUARE_CELL")
    else:
        def policy_color(pixel):
            if profile["transparent_rgb"] == "visible" and pixel[3] == 0:
                return (0, 0, 0, 0)
            return pixel
        allowed = {policy_color(rgba(c)) for c in profile["allowed_palette"]}
        visible = set()
        bad_cells = set()
        outside = partial = nonopaque = 0
        raw = image.load()
        for y in range(ih):
            for x in range(iw):
                p = policy_color(raw[x, y])
                if p != policy_color(raw[x - x % scale, y - y % scale]):
                    bad_cells.add((x // scale, y // scale))
                outside += p not in allowed
                nonopaque += p[3] != 255
                partial += 0 < p[3] < 255
                if p[3]:
                    visible.add(p[:3])
        measured = {"outside_palette_source_pixels": outside, "nonuniform_rgba_cells": len(bad_cells),
                    "visible_rgb_colors_source": len(visible), "partial_alpha_source_pixels": partial}
        if bad_cells:
            fatal.extend(("NON_SOLID_GRID_CELLS", "OFF_GRID_PIXELS"))
        if outside:
            fatal.append("COLOR_OUTSIDE_ALLOWED_PALETTE")
        if len(visible) > profile["max_colors"]:
            fatal.append("PALETTE_OVER_BUDGET")
        if profile["alpha"] == "opaque" and nonopaque:
            fatal.append("NON_OPAQUE_ALPHA")
        if profile["alpha"] == "binary" and partial:
            fatal.append("PARTIAL_ALPHA")
    return {"status": "fail" if fatal else "pass", "fail_codes": sorted(fatal), "metrics": measured,
            "decoded_sha256": hashlib.sha256(image.tobytes()).hexdigest(), "size": [iw, ih]}


def render_matches(spec, output):
    """Check exact authored cell colors in both saved exports, independently of profile policy."""
    colors = {token: bytes(rgba(value)) for token, value in spec["palette"].items()}
    for filename, scale in (("native.png", 1), ("rendered.png", spec["scale"])):
        expected = b"".join(b"".join(colors[t] * scale for t in row) * scale for row in spec["rows"])
        size = (len(spec["rows"][0]) * scale, len(spec["rows"]) * scale)
        with (output / filename).open("rb") as source, Image.open(source) as image:
            if image.size != size or image.convert("RGBA").tobytes() != expected:
                return False
    return True


def command(script, args, case_dir):
    proc = subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=case_dir,
                          capture_output=True, text=True, check=False)
    if proc.returncode not in (0, 2):
        raise RuntimeError(f"{script} exited {proc.returncode}: {proc.stderr.strip()}")
    return proc


def audited(case_dir, relative_path, profile, stage):
    candidate = case_dir / relative_path
    independent = oracle(candidate, profile)
    proc = command("pixelwright.py", ["inspect", relative_path, "--profile", "profile.json",
                                      "--out-dir", stage], case_dir)
    report_path = case_dir / stage / "report.json"
    if not report_path.is_file():
        raise RuntimeError(f"Missing audit report at {stage}: {proc.stderr.strip()}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    # The product emits resolved live paths. Validate those paths before relocating
    # just these two provenance fields for the portable, replayable case archive.
    for key, expected in (("source_path", relative_path), ("profile_path", "profile.json")):
        value = Path(report["provenance"][key]).relative_to(case_dir.resolve()).as_posix()
        if value != expected:
            raise ValueError(f"Unexpected {key} in {stage}: {value}")
        report["provenance"][key] = value
    save_json(report_path, report)
    codes = sorted(i["code"] for i in report["issues"] if i["severity"] == "fail")
    metrics = {k: report["metrics"].get(k) for k in independent["metrics"]}
    expected_status = independent["status"]
    agrees = (report["status"] == expected_status and proc.returncode == (0 if expected_status == "pass" else 2)
              and codes == independent["fail_codes"] and metrics == independent["metrics"]
              and report["provenance"]["source_sha256"] == digest(candidate)
              and report["provenance"]["decoded_rgba_sha256"] == independent["decoded_sha256"]
              and report["provenance"]["profile_sha256"] == digest(case_dir / "profile.json"))
    return {"version": report["version"], "candidate": relative_path, "candidate_sha256": digest(candidate),
            "report": f"{stage}/report.json", "report_sha256": digest(report_path), "cli_exit": proc.returncode,
            "status": report["status"], "fail_codes": codes, "oracle": independent, "agrees": agrees}


def build(case_dir, dest, spec):
    proc = command("pixel_build.py", ["--spec", "spec.json", "--out-dir", dest], case_dir)
    if proc.returncode != 0:
        raise RuntimeError(f"Build failed at {dest}: {proc.stderr.strip()}")
    output = case_dir / dest
    manifest = json.loads((output / "build.json").read_text(encoding="utf-8"))
    if Path(manifest["input"]["path"]).resolve() != (case_dir / "spec.json").resolve():
        raise ValueError(f"Unexpected builder input path in {dest}")
    manifest["input"]["path"] = "spec.json"
    save_json(output / "build.json", manifest)
    files = ("rendered.png", "native.png")
    return {"version": manifest["pixelwright_version"], "manifest": f"{dest}/build.json", "pixels_match_artwork": render_matches(spec, output),
            "hashes_match": (manifest["input"]["sha256"] == digest(case_dir / "spec.json") and
                             all(manifest["outputs"][name]["sha256"] == digest(output / name) for name in files))}


def verify(out_dir: Path) -> dict:
    """Independently replay the oracle on archived PNGs and check ordered evidence for each stage."""
    out_dir = Path(out_dir)
    checked_cases = checked_audits = recoveries = 0
    findings = []
    try:
        summary = json.loads((out_dir / "contracts.json").read_text(encoding="utf-8"))
        cases = [json.loads(line) for line in (out_dir / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
        events = [json.loads(line) for line in (out_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
        by_case = {}
        for event in events:
            by_case.setdefault(event["case"], []).append(event)
        if not cases or len(cases) != summary["case_count"] or len(cases) != len(by_case):
            findings.append("Case count differs between ledger, index and summary")
        archive_path = out_dir / "evidence.zip"
        if digest(archive_path) != summary["archive_sha256"]:
            findings.append("Archive SHA-256 mismatch")
        with ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                findings.append("Damaged archive member")
            for index, case in enumerate(cases, 1):
                name = f"case-{index:04}"
                base = ZipPath(archive, at=name + "/")
                stages = by_case[name]
                profile = json.loads((base / "profile.json").read_bytes())
                spec = json.loads((base / "spec.json").read_bytes())
                positive = case["control"] == "hidden_rgb_visible"
                expected_stages = ["contract_frozen", "build_original", "audit_original",
                                   "inject_control", "audit_control"]
                attempts = [("original/rendered.png", "audit-original", "pass"),
                            ("control.png", "audit-control", "pass" if positive else "fail")]
                if not positive:
                    expected_stages += ["diagnosis", "regenerate", "reaudit"]
                    attempts.append(("recovered/rendered.png", "audit-recovered", "pass"))
                expected_stages.append("case_closed")
                if ([e["stage"] for e in stages] != expected_stages or case["case"] != name or
                        case["status"] != "pass" or stages[-1]["status"] != "pass" or
                        stages[0]["seed"] != case["seed"] or stages[0]["control"] != case["control"] or
                        case["profile"] != profile or stages[0]["spec_sha256"] != digest(base / "spec.json") or
                        case["spec_sha256"] != stages[0]["spec_sha256"] or
                        case["profile_sha256"] != stages[0]["profile_sha256"] or
                        case["profile_sha256"] != digest(base / "profile.json")):
                    findings.append(f"{name}: incomplete stages or changed frozen inputs")
                control = case["attempts"][1]
                if (control["fail_codes"] != expected_codes(case["control"], len(spec["rows"][0])) or
                        control["oracle"]["decoded_sha256"] == case["attempts"][0]["oracle"]["decoded_sha256"]):
                    findings.append(f"{name}: control did not exercise its declared condition")
                if not positive and [e["stage"] for e in stages] == expected_stages:
                    diagnosis = stages[5]
                    if (not diagnosis.get("cause") or diagnosis["cause"] != case["injection"].get("cause") or
                            not diagnosis.get("correction") or diagnosis.get("measured") != case["attempts"][1]["oracle"]):
                        findings.append(f"{name}: missing diagnosis or remedy for the control failure")
                if summary.get("schema_version") == 2:
                    for export in (["original"] if positive else ["original", "recovered"]):
                        build_record = json.loads((base / export / "build.json").read_bytes())
                        if (build_record["input"]["path"] != "spec.json" or
                                build_record["pixelwright_version"] != summary["pixelwright_version"]):
                            findings.append(f"{name}/{export}: invalid build provenance")
                if not render_matches(spec, base / "original"):
                    findings.append(f"{name}: saved exports disagree with authored cells")
                for (source, audit, expected), entry in zip(attempts, case["attempts"], strict=True):
                    png = (base / source).read_bytes()
                    actual = oracle(io.BytesIO(png), profile)
                    report_file = base / audit / "report.json"
                    report = json.loads(report_file.read_bytes())
                    if (summary.get("schema_version") == 2 and
                            (report["provenance"]["source_path"] != source or
                             report["provenance"]["profile_path"] != "profile.json" or
                             report["version"] != summary["pixelwright_version"] or entry["version"] != report["version"])):
                        findings.append(f"{name}/{audit}: invalid audit provenance")
                    encoded_hash = hashlib.sha256(png).hexdigest()
                    codes = sorted(i["code"] for i in report["issues"] if i["severity"] == "fail")
                    metrics = {key: report["metrics"].get(key) for key in actual["metrics"]}
                    if (actual != entry["oracle"] or not entry["agrees"] or actual["status"] != expected or
                            report["status"] != expected or entry["status"] != expected or
                            entry["candidate"] != source or entry["report"] != audit + "/report.json" or
                            entry["report_sha256"] != digest(report_file) or entry["candidate_sha256"] != encoded_hash or
                            actual["fail_codes"] != codes or entry["fail_codes"] != codes or metrics != actual["metrics"] or
                            entry["cli_exit"] != (0 if expected == "pass" else 2) or report["contract"] != profile or
                            report["provenance"]["decoded_rgba_sha256"] != actual["decoded_sha256"] or
                            report["provenance"]["profile_sha256"] != case["profile_sha256"] or
                            report["provenance"]["source_sha256"] != encoded_hash or
                            not all((base / audit / f).is_file() for f in ("grid_overlay.png", "grid_lines.png"))):
                        findings.append(f"{name}/{audit}: record differs from independently decoded artifact")
                    checked_audits += 1
                if not positive:
                    if (not render_matches(spec, base / "recovered") or
                            digest(base / "recovered/rendered.png") != digest(base / "original/rendered.png")):
                        findings.append(f"{name}: recovery differs from frozen drawing")
                    recoveries += 1
                checked_cases += 1
        if (checked_audits != summary["strict_audits"] or checked_audits != summary["oracle_agreements"] or
                checked_cases != summary["passed_cases"] or recoveries != summary["injected_faults_rejected"] or
                recoveries != summary["verified_recoveries"] or summary["builds"] != checked_cases + recoveries or
                checked_cases - recoveries != summary["positive_hidden_rgb_controls"]):
            findings.append("Reported counts disagree with retained evidence")
    except (KeyError, ValueError, TypeError, IndexError, OSError, RuntimeError, BadZipFile) as exc:
        findings.append(str(exc))
    return {"status": "fail" if findings else "pass", "checked_cases": checked_cases,
            "checked_audits": checked_audits, "checked_recoveries": recoveries, "findings": findings}


def run(out_dir: Path, seed: int, cases: int = 32) -> dict:
    if type(cases) is not int or cases < 1:
        raise ValueError("cases must be a positive integer")
    out_dir = Path(out_dir)
    if out_dir.is_symlink() or (out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir()))):
        raise ValueError("Choose a new or empty contract study directory")
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    families = []
    while len(families) < cases:
        families.extend(rng.sample(FAMILIES, len(FAMILIES)))
    summary = {"schema_version": 2, "pixelwright_version": None, "seed": seed, "case_count": cases, "passed_cases": 0, "builds": 0,
               "strict_audits": 0, "oracle_agreements": 0, "positive_hidden_rgb_controls": 0,
               "injected_faults_rejected": 0, "verified_recoveries": 0, "failed_cases": []}
    coverage = {k: Counter() for k in ("family", "logical_size", "scale", "alpha", "transparent_rgb", "max_colors")}
    scale_order = rng.sample(SCALES, len(SCALES))
    with ((out_dir / "cases.jsonl").open("x", encoding="utf-8") as results,
          (out_dir / "events.jsonl").open("x", encoding="utf-8") as events,
          ZipFile(out_dir / "evidence.zip", "x", compression=ZIP_DEFLATED) as archive,
          TemporaryDirectory(prefix="pixelwright-contracts-") as temp):
        for index, family in enumerate(families[:cases]):
            name = f"case-{index + 1:04}"
            case_dir = Path(temp) / name
            case_dir.mkdir()
            case_seed = rng.getrandbits(63)
            case_rng = random.Random(case_seed)
            def record(stage, **details):
                append_line(events, {"utc": datetime.now(timezone.utc).isoformat(), "case": name,
                                     "stage": stage, **details})
            spec, profile, spare = contract(case_rng, index, family, scale_order[index % len(scale_order)])
            save_json(case_dir / "spec.json", spec)
            save_json(case_dir / "profile.json", profile)
            profile_hash = digest(case_dir / "profile.json")
            spec_hash = digest(case_dir / "spec.json")
            record("contract_frozen", seed=case_seed, control=family, profile_sha256=profile_hash, spec_sha256=spec_hash)
            case = {"case": name, "seed": case_seed, "control": family, "profile": profile,
                    "spec_sha256": spec_hash, "profile_sha256": profile_hash, "attempts": []}
            for key in coverage:
                value = family if key == "family" else profile[key]
                coverage[key][str(value)] += 1
            try:
                original_build = build(case_dir, "original", spec)
                summary["builds"] += 1
                if summary["pixelwright_version"] is None:
                    summary["pixelwright_version"] = original_build["version"]
                record("build_original", **original_build)
                baseline = audited(case_dir, "original/rendered.png", profile, "audit-original")
                case["attempts"].append(baseline)
                record("audit_original", status=baseline["status"], agrees=baseline["agrees"])
                fault = mutate(case_dir / "original/rendered.png", case_dir / "control.png", family, spec, spare, case_rng)
                case["injection"] = fault
                record("inject_control", **fault)
                control = audited(case_dir, "control.png", profile, "audit-control")
                case["attempts"].append(control)
                record("audit_control", status=control["status"], agrees=control["agrees"], fail_codes=control["fail_codes"])
                positive = family == "hidden_rgb_visible"
                expected_control = "pass" if positive else "fail"
                control_confirmed = (control["agrees"] and control["status"] == expected_control and
                                     control["fail_codes"] == expected_codes(family, len(spec["rows"][0])) and
                                     control["oracle"]["decoded_sha256"] != baseline["oracle"]["decoded_sha256"])
                summary["injected_faults_rejected"] += int(not positive and control_confirmed)
                summary["positive_hidden_rgb_controls"] += int(positive and control_confirmed)
                success = all((original_build["pixels_match_artwork"], original_build["hashes_match"],
                               baseline["agrees"], baseline["status"] == "pass", control_confirmed))
                if not positive:
                    record("diagnosis", cause=fault["cause"], measured=control["oracle"],
                           correction="Remove the injected export operation and rebuild from the frozen authored cells.")
                    rebuilt = build(case_dir, "recovered", spec)
                    summary["builds"] += 1
                    record("regenerate", **rebuilt)
                    final = audited(case_dir, "recovered/rendered.png", profile, "audit-recovered")
                    case["attempts"].append(final)
                    recovered = (rebuilt["pixels_match_artwork"] and rebuilt["hashes_match"] and final["agrees"]
                                 and final["status"] == "pass" and baseline["candidate_sha256"] == final["candidate_sha256"]
                                 and profile_hash == digest(case_dir / "profile.json") and spec_hash == digest(case_dir / "spec.json"))
                    record("reaudit", status=final["status"], restored_original=recovered)
                    summary["verified_recoveries"] += int(control_confirmed and recovered)
                    success = success and recovered
                if index == 0:
                    specimen = out_dir / "specimen"
                    specimen.mkdir()
                    for source in ("original/rendered.png", "original/native.png", "audit-original/grid_overlay.png",
                                   "control.png", "audit-control/report.json", "audit-control/grid_overlay.png",
                                   "profile.json", "spec.json"):
                        saved = specimen / source
                        saved.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(case_dir / source, saved)
                case["status"] = "pass" if success else "fail"
            except (OSError, ValueError, RuntimeError) as exc:
                case.update(status="fail", error=str(exc))
                record("execution_error", detail=str(exc))
            summary["strict_audits"] += len(case["attempts"])
            summary["oracle_agreements"] += sum(a["agrees"] for a in case["attempts"])
            if case["status"] == "pass":
                summary["passed_cases"] += 1
            else:
                summary["failed_cases"].append(name)
            for path in sorted(case_dir.rglob("*")):
                if path.is_file():
                    # Timing belongs in events.jsonl; two identical runs produce the same evidence ZIP.
                    info = ZipInfo((Path(name) / path.relative_to(case_dir)).as_posix())
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
            record("case_closed", status=case["status"], evidence_prefix=name)
            append_line(results, case)
            shutil.rmtree(case_dir)  # Every file just entered the campaign archive.
    summary.update(status="pass" if summary["passed_cases"] == cases else "fail",
                   coverage={key: dict(sorted(tallies.items())) for key, tallies in coverage.items()},
                   report="contracts.json", cases="cases.jsonl", events="events.jsonl", archive="evidence.zip",
                   archive_sha256=digest(out_dir / "evidence.zip"),
                   archive_layout="Paths in the index, archived build manifests and archived audit provenance resolve from case-NNNN/. CLI absolute input paths are validated and relocated before archiving.",
                   clean="specimen/original/rendered.png", grid="specimen/audit-original/grid_overlay.png")
    save_json(out_dir / "contracts.json", summary)
    summary["verification"] = verify(out_dir)
    if summary["verification"]["status"] != "pass":
        summary["status"] = "fail"
    save_json(out_dir / "contracts.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261201)
    parser.add_argument("--cases", type=int, default=32)
    parser.add_argument("--verify", action="store_true", help="Check an existing campaign without changing its files.")
    args = parser.parse_args()
    result = verify(args.out_dir) if args.verify else run(args.out_dir, args.seed, args.cases)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "pass" else 1)
