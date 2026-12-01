"""Regressions for incomplete qualification records and policy-specific hidden RGB."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import study_contracts as study


class ContractStudyTests(unittest.TestCase):
    def test_verify_requires_diagnosis_and_reaudit(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            result = study.run(out, seed=20261201, cases=2)
            self.assertEqual(result["status"], "pass")
            self.assertGreater(result["verified_recoveries"], 0)
            journal = out / "events.jsonl"
            lines = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
            for removed_stage in ("diagnosis", "reaudit"):
                with self.subTest(stage=removed_stage):
                    journal.write_text("".join(json.dumps(e) + "\n" for e in lines if e["stage"] != removed_stage),
                                       encoding="utf-8")
                    self.assertEqual(study.verify(out)["status"], "fail")

    def test_oracle_distinguishes_invisible_byte_drift(self):
        profile = {"logical_size": "1x1", "scale": 2, "alpha": "binary", "max_colors": 1,
                   "allowed_palette": ["#00000000"], "transparent_rgb": "visible"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "hidden.png"
            image = Image.new("RGBA", (2, 2))
            image.putpixel((1, 1), (17, 128, 255, 0))
            image.save(path)
            self.assertEqual(study.oracle(path, profile)["status"], "pass")
            profile["transparent_rgb"] = "exact"
            observed = study.oracle(path, profile)
            self.assertEqual(observed["metrics"]["nonuniform_rgba_cells"], 1)
            self.assertEqual(observed["metrics"]["outside_palette_source_pixels"], 1)
            self.assertEqual(observed["status"], "fail")


if __name__ == "__main__":
    unittest.main()
