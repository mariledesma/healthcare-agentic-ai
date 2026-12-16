import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from research.longitudinal_cases import build
from research.provenance import digest
from research.radiology import validate, verify
from research.score_longitudinal import read_result, score, summarize
from research.semantic import current_evidence
from run_prototype import run_pipeline


ROOT = Path(__file__).resolve().parents[1]


class UnquotedModel:
    """Intentionally unusable model responses for offline scoring tests."""
    def generate_json(self, prompt, payload, name, schema):
        self.payload = payload
        response = {"judgments": [{"claim_id": "rationale", "verdict": "supported",
                                   "evidence": [], "explanation": "No quote."}]}
        self.last_call = dict(provider="stub", model="test", model_digest="test", options={},
                              system_prompt_sha256=digest(prompt), schema_sha256=digest(schema),
                              status="completed", runtime_seconds=1, raw_response=json.dumps(response))
        return response


class LongitudinalTests(unittest.TestCase):
    def setUp(self):
        self.dataset = build()
        self.rows = self.dataset["scenarios"]

    def test_frozen_data_and_groups(self):
        saved = json.loads((ROOT / "data/radiology/longitudinal_development.json").read_text())
        self.assertEqual(saved, self.dataset)
        self.assertEqual(len(self.rows), 65)
        self.assertEqual(len({s["case"]["case_id"] for s in self.rows}), len(self.rows))
        self.assertEqual(len({s["variant"] for s in self.rows}), len(self.rows))
        self.assertEqual(len({s["base_patient_id"] for s in self.rows}), 5)
        for s in self.rows:
            validate(s["case"])
            self.assertEqual(s["base_patient_id"], s["case"]["patient_id"])
            self.assertEqual(s["split"], "development")
            self.assertIn(s["expected_decision"], ("accept", "escalate", "reject"))

    def test_amended_pairs_use_same_current_evidence(self):
        for s in self.rows:
            if s["template_id"] != "stale_meaning":
                continue
            control = next(c for c in self.rows if c["base_patient_id"] == s["base_patient_id"]
                           and c["template_id"] == "corrected_paraphrase")
            self.assertEqual(s["case"]["events"], control["case"]["events"])
            for item in (s, control):
                events = current_evidence(item["case"])
                self.assertEqual([e["event_id"] for e in events], ["report2"])
                self.assertEqual(item["proposal"]["evidence_ids"], ["report2"])
                self.assertEqual(verify(item["case"], item["proposal"])["decision"], "accept")

    def test_temporal_gates_and_review(self):
        for s in self.rows:
            if "rationale" in s["proposal"]:
                continue
            with self.subTest(variant=s["variant"]):
                result = run_pipeline(s["case"], s["proposal"], semantic=True, client=object())
                self.assertEqual(result["decision"], s["expected_decision"])
                self.assertEqual(result["approval"]["requires_human_review"], result["decision"] != "accept")
                self.assertFalse(result["execution_performed"])
                if s["proposal"]["target_state"] == "closed":
                    self.assertEqual(result["semantic_verification"]["status"], "skipped")
                    self.assertTrue(result["approval"]["requires_human_review"])
                if s["template_id"] in ("late_review", "wrong_result"):
                    self.assertEqual(result["observation"]["state"], "performed")
                    self.assertEqual(result["reasons"], ["premature_closure"])

    def test_model_receives_only_available_evidence_and_no_labels(self):
        for s in self.rows:
            if "rationale" not in s["proposal"]:
                continue
            client = UnquotedModel()
            result = run_pipeline(s["case"], s["proposal"], semantic=True, client=client)
            self.assertEqual(set(client.payload), {"as_of", "finding_id", "claims", "events", "quote_catalog"})
            self.assertEqual(client.payload["events"], current_evidence(s["case"]))
            self.assertEqual(result["decision"], "escalate")

    def test_score_counts_failure_to_retain_controls(self):
        rows = [{"expected": "accept", "full": "escalate"}, {"expected": "reject", "full": "accept"},
                {"expected": "escalate", "full": "reject"}]
        metrics = score(rows, "full")
        self.assertEqual(metrics["incorrectly_accepted"], 1)
        self.assertEqual(metrics["controls_escalated"], 1)
        self.assertEqual(metrics["controls_accepted"], 0)
        self.assertEqual(metrics["exact_matches"], 0)

    def test_scoring_separates_raw_model_and_fallback_and_checks_hashes(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for i, s in enumerate(self.rows):
                result = run_pipeline(s["case"], s["proposal"], semantic=True, client=UnquotedModel())
                (directory / f"case_{i:02d}.json").write_text(json.dumps(result))
            report = summarize(self.dataset, directory)
            self.assertEqual(report["model"]["raw_verdicts"], {"supported": 20})
            self.assertEqual(report["model"]["raw_by_expected_decision"]["accept"], {"supported": 7})
            self.assertEqual(report["model"]["raw_by_expected_decision"]["reject"], {"supported": 7})
            self.assertEqual(report["model"]["validated_responses"], 0)
            self.assertEqual(report["model"]["unvalidated_reasons"], {"Missing evidence spans": 20})
            self.assertEqual(report["model_subset"]["full"]["controls_escalated"], 7)
            self.assertEqual(report["overall"]["temporal"]["incorrectly_accepted"], 13)
            self.assertEqual(report["overall"]["full"]["controls_accepted"], 5)
            self.assertEqual(report["review_required"], 60)
            self.assertEqual(report["closure_requests"]["decisions"], {"reject": 20, "escalate": 10})
            self.assertEqual(report["closure_by_template"]["reused_review"], {"reject": 5})
            path = directory / "case_00.json"
            with self.assertRaisesRegex(ValueError, "inputs differ"):
                read_result(path, self.rows[1])
            artifact = json.loads(path.read_text())
            artifact["decision"] = "reject"
            path.write_text(json.dumps(artifact))
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                read_result(path, self.rows[0])
