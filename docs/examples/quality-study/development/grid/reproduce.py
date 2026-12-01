"""Replay the cyan grid regression with the archived and working checkers."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import PIL
from PIL import Image


ROOT = Path(__file__).resolve().parents[5]
CHECKER = "pixelwright/scripts/pixel_qa.py"
BASELINE = "c870d29abf3b8f812c9890165a9ace0c1097799d"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_case(out, name, checker, baseline):
    arguments = ["inspect", "source.png", "--logical-size", "70x10", "--out-dir", name]
    started = datetime.now(timezone.utc).isoformat()
    result = subprocess.run([sys.executable, str(checker), *arguments], cwd=out,
                            capture_output=True, text=True, check=True)
    summary = json.loads(result.stdout)
    folder = out / name
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    with Image.open(out / "source.png") as image, Image.open(folder / "grid_overlay.png") as overlay:
        changed = np.any(np.asarray(overlay.convert("RGB")) != np.asarray(image.convert("RGB")), axis=2)
    with Image.open(folder / "grid_lines.png") as image:
        lines = np.asarray(image.getchannel("A")) > 0
    y, x = np.ogrid[:20, :140]
    expected = (x % 2 == 0) | (y % 2 == 0)
    same_source = report["provenance"]["source_sha256"] == digest(out / "source.png")
    if not same_source or report["status"] != "pass" or not np.array_equal(lines, expected):
        raise ValueError(f"{name} did not inspect the declared source and grid")
    visible = int(np.count_nonzero(changed & expected))
    outside = int(np.count_nonzero(changed & ~expected))
    if visible != (0 if baseline else 2100) or outside != 0:
        raise ValueError(f"{name}: {visible} visible boundary samples, {outside} interior changes")
    return {
        "checker_path": CHECKER, "checker_version": report["version"], "checker_sha256": digest(checker),
        "checker_source": BASELINE if baseline else "working_tree",
        "arguments": arguments, "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "exit_code": result.returncode, "audit_status": summary["status"],
        "expected_boundary_samples": int(expected.sum()), "visible_boundary_samples": visible,
        "changed_interior_samples": outside,
        "files_sha256": {f.name: digest(f) for f in sorted(folder.iterdir())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path, help="Fresh directory for source, both audits and verification")
    out = parser.parse_args().out_dir.resolve()
    archived = subprocess.check_output(["git", "show", f"{BASELINE}:{CHECKER}"], cwd=ROOT)
    out.mkdir(parents=True, exist_ok=False)
    Image.new("RGBA", (140, 20), (0, 215, 245, 255)).save(out / "source.png")
    with TemporaryDirectory() as temp:
        old_checker = Path(temp) / "pixel_qa.py"
        old_checker.write_bytes(archived)
        before = verify_case(out, "before", old_checker, baseline=True)
    after = verify_case(out, "after", ROOT / CHECKER, baseline=False)
    evidence = {
        "logical_size": [70, 10], "source_size": [140, 20], "cell_size": [2, 2],
        "rgba": [0, 215, 245, 255], "source_sha256": digest(out / "source.png"),
        "python": sys.version.split()[0], "pillow": PIL.__version__, "numpy": np.__version__,
        "before": before, "after": after,
    }
    (out / "verification.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
