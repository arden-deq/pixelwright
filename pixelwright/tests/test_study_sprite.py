"""Verify retained walk evidence against independently decoded and replayed artwork."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import study_sprite as study


class SpriteEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.base = Path(temporary.name)
        cls.result = study.run(cls.base, 123)

    def check_tamper(self, name, mutate):
        path = self.base / name
        original = path.read_bytes()
        try:
            mutate(path)
            proof = study.verify(self.base)
            self.assertEqual(proof["status"], "fail")
            self.assertTrue(proof["findings"])
        finally:
            path.write_bytes(original)

    def test_measures_every_saved_attempt_and_frame(self):
        self.assertEqual(self.result["status"], "pass")
        proof = study.verify(self.base)
        self.assertEqual(proof, json.loads((self.base / "verification.json").read_text()))
        self.assertEqual((proof["checked_attempts"], proof["checked_frames"]), (3, 24))

    def test_missing_diagnosis_and_forged_observation_rejected(self):
        def remove_diagnosis(path):
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows = [row for row in rows if row["stage"] != "diagnose_and_redraw"]
            path.write_text("".join(json.dumps({**row, "index": i}) + "\n" for i, row in enumerate(rows, 1)))

        def move_diagnosis_before_check(path):
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[4], rows[5] = rows[5], rows[4]
            rows[4]["utc"], rows[5]["utc"] = rows[5]["utc"], rows[4]["utc"]
            path.write_text("".join(json.dumps({**row, "index": i}) + "\n" for i, row in enumerate(rows, 1)))

        def move_landmark(path):
            obs = json.loads(path.read_text())
            obs["states"]["walk"]["frames"][3]["landmarks"]["near_toe"][0] += 1
            study.write_json(path, obs)

        self.check_tamper("events.jsonl", remove_diagnosis)
        self.check_tamper("events.jsonl", move_diagnosis_before_check)
        self.check_tamper("redraw/observations.json", move_landmark)

    def test_altered_frame_profile_and_summary_rejected(self):
        def mark_frame(path):
            with Image.open(path) as source:
                frame = source.convert("RGBA")
            frame.putpixel((2, 2), (1, 2, 3, 255))
            frame.save(path)

        def loosen_profile(path):
            profile = json.loads(path.read_text())
            profile["max_colors"] = 256
            study.write_json(path, profile)

        def invent_contact(path):
            summary = json.loads(path.read_text())
            summary["measurements"]["foot_contacts"][0]["drift"] = .5
            study.write_json(path, summary)

        self.check_tamper("redraw/audit/walk/frames/002.native.png", mark_frame)
        self.check_tamper("redraw/audit/walk/profile.json", loosen_profile)
        self.check_tamper("result.json", invent_contact)


if __name__ == "__main__":
    unittest.main()
