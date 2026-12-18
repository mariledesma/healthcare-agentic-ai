import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from api.main import app
from research.phase4b import consult, verify_candidate, verify_state
from research.phase4_cases import examples
from research.temporal_study import event, scenario, standard, time_at
from tests.test_longitudinal_v2 import MockProvider


def evaluate(events, target, **kw):
    row = scenario("DEV-RP", "sequence", events, target, None, **kw)
    return verify_state(row["case"], row["proposal"])


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.events = standard()[:5] + [event("cancel", "canceled", 5),
            event("order2", "order", 6, exam_id="Y"), event("acq", "performed", 7, exam_id="Y")]

    def test_reset_is_explicit_not_erased(self):
        for events in (self.events, self.events[::-1]):
            d = evaluate(events, "performed")
            self.assertEqual((d["exam_id"], d["action"]), ("Y", "accept"))
            self.assertIn("cancel", d["required"])
            ids = [i for i in d["required"] if i != "cancel"]
            self.assertEqual(evaluate(events, "performed", ids=ids)["action"], "clarify")
            self.assertEqual(evaluate(events, "performed", exam_id="exam")["action"], "reject")

    def test_cancellation_history_is_not_the_basis_of_a_new_unsupported_claim(self):
        result = evaluate(self.events[:-1], "reviewed")
        self.assertEqual((result["action"], result["state_evidence"]), ("reject", "insufficient"))

    def test_two_resets_and_unobserved_cancellation(self):
        events = self.events[:-1] + [event("stop", "canceled", 7, exam_id="Y"),
                                     event("new", "order", 9, exam_id="Z")]
        self.assertEqual(evaluate(events, "ordered")["exam_id"], "Z")
        events[5]["recorded_at"] = time_at(12)
        self.assertEqual(evaluate(events, "ordered", cutoff=10)["reason"], "exam_scope_required")

    def test_unsafe_cancellation_does_not_imply_sequence(self):
        for change in (dict(assertion_status="uncertain"), dict(conflicts_with=["o"]),
                       dict(occurred_at=time_at(6), recorded_at=time_at(6))):
            events = self.events.copy()
            events[5] = dict(events[5], **change)
            self.assertNotEqual(evaluate(events, "performed")["action"], "accept")
        self.assertNotEqual(evaluate(self.events + [event("old", "performed", 4.5)],
                                     "performed")["action"], "accept")

    def test_replaced_recommendation_requires_explicit_order_binding(self):
        events = standard()[:3] + [event("revised", "recommendation", 4, replaces_recommendation="rec"),
                                  event("linked", "order", 5)]
        self.assertEqual(evaluate(events, "ordered", ids=["r","revised","linked"])["reason"],
                         "unbound_recommendation")
        events[-1]["recommendation_id"] = "revised"
        self.assertEqual(evaluate(events, "ordered", ids=["r","revised","linked"])["action"], "accept")

    def test_fork_under_later_report_requires_reconciliation(self):
        events = standard()[:1] + [event("other", "report", 1, version=1, text="Other."),
                        event("new", "report", 2, version=2, supersedes="r", text="Correction.")]
        result = evaluate(events, "identified", ids=["new"])
        self.assertEqual((result["action"], result["evidence"]), ("human_review", "conflicting"))

    def test_all_development_controls(self):
        for row in examples():
            d = verify_state(row["case"], row["proposal"])
            self.assertEqual((d["state"], d["action"]), (row["reference"]["state"], row["reference"]["route"]))
            self.assertFalse(d["execution_performed"] or d["message_sent"])


class AtomTests(unittest.TestCase):
    def setUp(self):
        report = event("r", "report", 0, version=1, text="Left nodule. No pathology result is available.")
        self.row = scenario("DEV-AT", "atom", [report], "identified", None)
        self.claims = ["The nodule is left-sided.", "Pathology confirmed malignancy."]
        self.answer = dict(state="identified", citations=["r"], action="accept", explanation="Both.",
                           first=dict(evidence="supported", citations=["r"]),
                           second=dict(evidence="supported", citations=["r"]))

    def run_check(self):
        return verify_candidate(self.row["case"], self.row["proposal"], self.claims, self.answer)

    def test_missing_is_neither_proof_nor_refutation(self):
        for status in ("supported", "contradicted"):
            self.answer["second"]["evidence"] = status
            d = self.run_check()
            self.assertEqual(d["classes"], ["supported", "insufficient"])
            self.assertEqual(d["action"], "clarify")

    def test_incompatible_size_and_foreign_citation(self):
        self.row["case"]["events"][0]["text"] = "Left nodule measures 0.5 cm."
        self.claims[1] = "It measures 8 mm."
        self.assertEqual(self.run_check()["classes"], ["supported", "contradicted"])
        self.answer["second"]["citations"] = ["elsewhere"]
        self.assertEqual(self.run_check()["action"], "clarify")
        self.claims[1] = "It measures 5 mm."
        self.answer["second"]["citations"] = ["r"]
        self.assertEqual(self.run_check()["action"], "accept")

    def test_no_model_can_authorize_execution_or_advance_state(self):
        self.row["case"]["events"][0]["text"] = "Left nodule."
        self.claims[1] = "The scan is complete."
        self.assertEqual(self.run_check()["action"], "clarify")
        self.row["proposal"]["requested_operation"] = "submit"
        provider = MockProvider()
        result = consult(self.row["case"], self.row["proposal"], self.claims, provider)
        self.assertEqual(result["candidate"]["action"], "reject")
        self.assertIsNone(provider.last_call)

    def test_failure_and_incomplete_atom_coverage(self):
        d = consult(self.row["case"], self.row["proposal"], self.claims, MockProvider({}))
        self.assertEqual(d["candidate"]["action"], "human_review")
        with self.assertRaises(ValueError):
            consult(self.row["case"], self.row["proposal"], self.claims[:1], MockProvider())

    def test_stale_support_and_counterevidence(self):
        events = self.row["case"]["events"]
        events.append(dict(event("later", "attestation", 1, text="Correction."), patient_id="DEV-AT"))
        self.assertEqual(self.run_check()["action"], "human_review")
        events.append(dict(event("revised", "report", 3, version=2, text="New.", supersedes="r"),
                           patient_id="DEV-AT"))
        self.assertEqual(self.run_check()["classes"], ["outdated", "outdated"])
        self.assertEqual(self.run_check()["action"], "reject")

    def test_api_does_not_trust_supplied_verdict_or_roster(self):
        body = dict(case=self.row["case"], proposal=self.row["proposal"], claims=self.claims)
        with patch("llm.research_providers.local_provider", return_value=MockProvider(self.answer)), \
                patch("evaluation.audit_logger.AuditLogger.log") as audit:
            api = TestClient(app)
            url = "/radiology/v5/assess"
            self.assertEqual(api.post(url, json=dict(body, answer=self.answer)).status_code, 422)
            self.assertEqual(api.post(url, json=dict(body, roster={})).status_code, 422)
            result = api.post(url, json=body).json()
            self.assertEqual(result["candidate"]["action"], "clarify")
            self.assertFalse(result["execution_performed"])
            audit.assert_called_once()
