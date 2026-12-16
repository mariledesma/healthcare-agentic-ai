import unittest

from research.local_holdout import DATA, check_freeze, check_split, preflight, read
from research.score_local_holdout import paired_intervals


class LocalHoldoutTests(unittest.TestCase):
    def test_protocol_separation_and_lock(self):
        freeze, data = preflight()
        self.assertEqual(len(data["scenarios"]), 40)
        self.assertIn("research/semantic.py", freeze["files"])
        self.assertIn("prompts/semantic_catalog.txt", freeze["files"])
        self.assertIn("policy/approval_gate.py", freeze["files"])

    def test_freeze_mismatch(self):
        with self.assertRaisesRegex(ValueError, "Frozen file"):
            check_freeze({"files": {"research/radiology.py": "wrong"}})

    def test_repeated_template_report_or_patient_is_rejected(self):
        old = read(DATA.with_name("longitudinal_development.json"))["scenarios"][0]
        for which in ("template", "report", "patient"):
            data = read(DATA)
            row = data["scenarios"][0]
            if which == "template":
                row["template_id"] = old["template_id"]
            elif which == "report":
                row["case"]["events"][0]["text"] = old["case"]["events"][0]["text"]
            else:
                row["case"]["patient_id"] = row["base_patient_id"] = old["base_patient_id"]
            with self.subTest(which=which), self.assertRaisesRegex(ValueError, "overlap|Repeated"):
                check_split(data)

    def test_unbalanced_or_changed_pair_is_rejected(self):
        data = read(DATA)
        data["scenarios"][1]["expected_decision"] = data["scenarios"][0]["expected_decision"]
        with self.assertRaisesRegex(ValueError, "Unpaired"):
            check_split(data)

    def test_pairs_preserve_direction_and_denominators(self):
        rows = [
            {"patient": "a", "expected": "accept", "full": "accept", "temporal": "accept"},
            {"patient": "a", "expected": "reject", "full": "reject", "temporal": "accept"},
            {"patient": "b", "expected": "escalate", "full": "escalate", "temporal": "accept"},
            {"patient": "b", "expected": "accept", "full": "escalate", "temporal": "accept"},
        ]
        result = paired_intervals(rows, repetitions=200)
        self.assertEqual(result["histories"], 2)
        self.assertEqual(result["control_retention"]["change"], -50)
        self.assertEqual(result["incorrect_acceptance"]["percentile_95"], [-100, -100])
        self.assertEqual(result, paired_intervals(rows, repetitions=200))
        with self.assertRaisesRegex(ValueError, "per history"):
            paired_intervals(rows[:-1])
