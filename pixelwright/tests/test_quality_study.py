"""An interrupted campaign or a changed receipt must not verify."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import quality_study as study


class CampaignReplayTests(unittest.TestCase):
    def test_verifier_rejects_missing_stages_files_and_forged_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def sample_run(out, seed, **options):
                out.mkdir()
                summary = {"status": "pass", "seed": seed, "case_count": options.get("cases")}
                study.save(out / "contracts.json", summary)
                (out / "example.bin").write_bytes(b"sample")
                return summary

            with (patch.dict(study.SUITES, {"contracts": (study.study_contracts, "contracts.json")}, clear=True),
                  patch.object(study.study_contracts, "run", side_effect=sample_run),
                  patch.object(study.study_contracts, "verify", return_value={"status": "pass"})):
                self.assertEqual(study.run(root, seed=13, cases=6)["status"], "pass")
                self.assertEqual(study.verify(root)["status"], "pass")
                journal = root / "pipeline.jsonl"
                original = journal.read_bytes()
                lines = journal.read_text().splitlines()
                journal.write_text("\n".join(lines[:2] + lines[3:]) + "\n")
                self.assertEqual(study.verify(root)["status"], "fail")
                journal.write_bytes(original)
                (root / "contracts/example.bin").write_bytes(b"changed")
                self.assertIn("Saved evidence inventory or content has changed", study.verify(root)["findings"])
                (root / "contracts/example.bin").write_bytes(b"sample")
                (root / "verification.json").write_text(json.dumps({"status": "pass"}))
                self.assertEqual(study.verify(root)["status"], "fail")
                with self.assertRaises(ValueError):
                    study.run(root, seed=13, cases=6)
