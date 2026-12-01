#!/usr/bin/env python3
"""Generate, diagnose and independently replay Pixelwright's production examples."""
import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy
import PIL

import study_contracts
import study_scenes
import study_sprite

SUITES = {
    "contracts": (study_contracts, "contracts.json"),
    "scenes": (study_scenes, "scenes.json"),
    "sprite": (study_sprite, "result.json"),
}
ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def evidence_hashes(out):
    files = {}
    for suite in SUITES:
        for path in sorted((out / suite).rglob("*")):
            if path.is_file():
                files[path.relative_to(out).as_posix()] = sha(path)
    return files


def record(path, stage, **details):
    row = {"utc": datetime.now(timezone.utc).isoformat(), "stage": stage, **details}
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def verify(out):
    """Reopen the stored evidence. An interrupted or edited run must not pass."""
    findings, replay, art_reviews = [], {}, {}
    try:
        plan = read(out / "plan.json")
        events = [json.loads(line) for line in (out / "pipeline.jsonl").read_text(encoding="utf-8").splitlines()]
        expected = [("plan_frozen", None)]
        for name in SUITES:
            expected += [("suite_started", name), ("suite_generated", name), ("suite_replayed", name)]
        expected += [("evidence_indexed", None)]
        if [(row["stage"], row.get("suite")) for row in events] != expected:
            findings.append("Missing, failed or out-of-order pipeline stage")
        stamps = [datetime.fromisoformat(row["utc"]) for row in events]
        if any(t.utcoffset() is None for t in stamps) or stamps != sorted(stamps):
            findings.append("Missing or out-of-order pipeline timestamps")
        if plan["schema_version"] != 1 or plan["suites"] != list(SUITES) or plan["cases"] < 1:
            findings.append("Invalid frozen campaign")
        if events[0].get("sha256") != sha(out / "plan.json"):
            findings.append("Frozen campaign differs from its recorded digest")
        index = read(out / "files.json")
        actual = evidence_hashes(out)
        if not actual or actual != index or sha(out / "files.json") != events[-1].get("sha256"):
            findings.append("Saved evidence inventory or content has changed")
        for name, (module, filename) in SUITES.items():
            records = [row for row in events if row.get("suite") == name]
            summary_path = out / name / filename
            summary = read(summary_path)
            if (len(records) != 3 or records[1].get("sha256") != sha(summary_path)
                    or records[1].get("status") != "pass" or records[2].get("status") != "pass" or summary["status"] != "pass"
                    or summary["seed"] != plan["seed"]):
                findings.append(f"{name}: summary, seed or stage mismatch")
            if name == "contracts" and summary["case_count"] != plan["cases"]:
                findings.append("Random contract count differs from plan")
            if name == "scenes":
                for case in summary["cases"]:
                    art_reviews[case["kind"]] = case["artistic_status"]
            if name == "sprite":
                art_reviews["courier_walk"] = summary["measurements"]["visual_review"]["status"]
            replay[name] = module.verify(out / name)
            if replay[name]["status"] != "pass":
                findings.append(f"{name}: evidence replay failed")
    except (OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        findings.append(f"Cannot verify recorded run: {exc}")
    art_pending = any(state != "accepted" for state in art_reviews.values())
    status = "review" if art_pending else "pass"
    if findings or "changes_needed" in art_reviews.values():
        status = "fail"
    result = {"status": status, "evidence_status": "fail" if findings else "pass",
              "art_reviews": art_reviews, "findings": findings, "replayed": replay}
    saved = out / "verification.json"
    if saved.exists():
        try:
            if read(saved) != result:
                findings.append("Saved verification differs from this replay")
        except (ValueError, OSError) as exc:
            findings.append(f"Unreadable saved verification: {exc}")
        if findings:
            result["status"] = result["evidence_status"] = "fail"
    return result


def run(out, seed, cases):
    if cases < 1:
        raise ValueError("--cases must be positive")
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"Use a new or empty output directory: {out}")
    sources = [Path(__file__), study_scenes.REVIEW_FILE, *(Path(module.__file__) for module, _ in SUITES.values()),
               *(ROOT / "pixelwright/scripts").glob("*.py")]
    plan = {"schema_version": 1, "seed": seed, "cases": cases, "suites": list(SUITES),
            "runtime": {"python": platform.python_version(), "pillow": PIL.__version__, "numpy": numpy.__version__},
            "source_sha256": {p.resolve().relative_to(ROOT).as_posix(): sha(p) for p in sources}}
    save(out / "plan.json", plan)
    journal = out / "pipeline.jsonl"
    record(journal, "plan_frozen", sha256=sha(out / "plan.json"))
    for name, (module, filename) in SUITES.items():
        record(journal, "suite_started", suite=name)
        try:
            args = {"cases": cases} if name == "contracts" else {}
            result = module.run(out / name, seed, **args)
            record(journal, "suite_generated", suite=name, status=result["status"], sha256=sha(out / name / filename))
            check = module.verify(out / name)
            record(journal, "suite_replayed", suite=name, status=check["status"])
        except Exception as exc:
            # The next suite has independent inputs; preserve this failure and keep its evidence.
            record(journal, "suite_error", suite=name, error=f"{type(exc).__name__}: {exc}")
    if any(sha(ROOT / name) != frozen for name, frozen in plan["source_sha256"].items()):
        record(journal, "inputs_changed", error="Study implementation changed during generation")
    hashes = evidence_hashes(out)
    save(out / "files.json", hashes)
    record(journal, "evidence_indexed", files=len(hashes), sha256=sha(out / "files.json"))
    report = verify(out)
    save(out / "verification.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    generate = commands.add_parser("run", help="Generate into a new or empty directory")
    generate.add_argument("--seed", type=int, default=20261201)
    generate.add_argument("--cases", type=int, default=32)
    for cmd in (generate, commands.add_parser("verify", help="Reopen and recheck existing evidence")):
        cmd.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    out = args.out_dir.resolve()
    try:
        result = run(out, args.seed, args.cases) if args.operation == "run" else verify(out)
    except (OSError, ValueError) as exc:
        print(f"Quality study: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 2


if __name__ == "__main__":
    raise SystemExit(main())
