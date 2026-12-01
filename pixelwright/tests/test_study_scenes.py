"""A grid-valid scene can still merge the airship with the moon or lose its audit history."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import study_scenes as study


class SceneStudyTests(unittest.TestCase):
    def test_airship_tail_crossed_the_moon_in_two_seeded_layouts(self):
        # These displayed logical coordinates were identified by looking at the exported images.
        for seed, cells in ((484984, [(100, 21), (100, 22)]), (215308, [(25, 17), (25, 18)])):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                corrected = study.plan_cases(seed)[2]
                original = {**corrected, "moon_x": corrected["initial_sky_layout_proposal_x"]}
                moon = bytes.fromhex(original["palette"]["moon"][1:])
                for label, plan in (("before", original), ("after", corrected)):
                    base = out / label
                    base.mkdir()
                    study.write(base / "brief.json", plan)
                    result = study.attempt(base, "candidate", plan, 3)
                    self.assertEqual(result["technical_status"], "pass")
                    self.assertEqual(
                        result["composition"]["checks"]["moon_subject_clearance"], label == "after"
                    )
                    if label == "before":
                        with (
                            Image.open(base / "candidate/sky.png") as sky,
                            Image.open(base / result["native"]) as final,
                        ):
                            for x, y in cells:
                                self.assertEqual(
                                    bytes(sky.getpixel((x * plan["scale"], y * plan["scale"]))), moon
                                )
                                self.assertNotEqual(bytes(final.getpixel((x, y))), moon)
                    else:
                        self.assertGreaterEqual(
                            result["composition"]["nearest_subject_to_moon_center"], 9.0
                        )
                        self.assertEqual(result["status"], "pass")

    def test_retained_record_rejects_changed_pixel_and_missing_diagnosis(self):
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "scenes"
            shutil.copytree(ROOT / "docs/examples/quality-study/scenes", copied)
            self.assertEqual(study.verify(copied)["status"], "pass")
            case = json.loads((copied / "scenes.json").read_text())["cases"][0]
            export = copied / case["kind"] / case["attempts"][-1]["rendered"]
            original = export.read_bytes()
            with Image.open(export) as image:
                changed = image.convert("RGBA")
            changed.putpixel((1, 1), (1, 2, 3, 255))
            changed.save(export)
            self.assertIn("rendered differs from layers", " ".join(study.verify(copied)["findings"]))

            export.write_bytes(original)
            (copied / case["kind"] / case["revisions"][0]).unlink()
            self.assertEqual(study.verify(copied)["status"], "fail")


if __name__ == "__main__":
    unittest.main()
