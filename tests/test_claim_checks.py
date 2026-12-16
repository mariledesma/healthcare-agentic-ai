import unittest

from research.claim_checks import asserted_steps, report_conflicts
from research.semantic import check, quote_catalog, resolve_quotes
from tests.test_radiology import fixture
from tests.test_semantic import Stub


def reply(*refs, verdict="supported"):
    return {"judgments": [{"claim_id": "rationale", "verdict": verdict,
                           "evidence_ids": list(refs), "explanation": "Test selection."}]}


class QuoteTests(unittest.TestCase):
    def test_selection_resolves_exactly_and_preserves_output(self):
        case, _ = fixture()
        catalog = quote_catalog(case["events"])
        response = reply("Q1", "Q4")
        resolved = resolve_quotes(response, catalog)["judgments"][0]["evidence"]
        self.assertEqual(resolved, [
            {"event_id": "e0", "field": "text", "quote": case["events"][0]["text"]},
            {"event_id": "e3", "field": "kind", "quote": "scheduled"},
        ])
        self.assertNotIn("evidence", response["judgments"][0])

    def test_no_invented_or_missing_selection_can_support(self):
        case, proposal = fixture()
        proposal["rationale"] = "Review documented."
        for refs in [(), ("Q0",), ("Q8",), ("Q1", "e3"), (None,), ({"quote": "bad"},)]:
            with self.subTest(refs=refs):
                result = check(case, proposal, Stub(reply(*refs)))
                self.assertEqual(result["decision"], "escalate")
                self.assertFalse(result["judgments"])

    def test_valid_key_for_uncited_event_cannot_establish_support(self):
        case, proposal = fixture()
        proposal.update(rationale="A review was documented.", evidence_ids=["e5"])
        result = check(case, proposal, Stub(reply("Q1")))
        self.assertEqual(result["decision"], "escalate")
        self.assertIn("claim-linked", result["reason"])

    def test_only_current_report_can_be_selected(self):
        case, proposal = fixture()
        report = case["events"][0]
        case["events"].append({**report, "event_id": "replacement", "version": 2,
                               "text": "The nodule measures 2.3 cm."})
        proposal.update(rationale="The nodule measures 23 mm.", evidence_ids=["replacement"])
        result = check(case, proposal, Stub(reply("Q1")))
        self.assertEqual(result["decision"], "accept")
        self.assertEqual(list(result["quote_catalog"]), ["Q1"])
        self.assertEqual(result["judgments"][0]["evidence"][0]["event_id"], "replacement")


class ClaimTests(unittest.TestCase):
    def flags(self, source, text):
        return report_conflicts({"text": text, "claim_id": "rationale", "evidence_ids": ["r"]},
                                {"text": source, "event_id": "r"})

    def test_attribute_disagreements(self):
        for source, claim, field in [
                ("Right renal lesion.", "Left renal lesion.", "side"),
                ("Lesion is 1.6 cm.", "Lesion measures 6 mm.", "size_mm"),
                ("Four liver lesions.", "Single liver lesion.", "count"),
                ("Mass is unchanged.", "The mass is growing larger.", "trend"),
                ("No nodule is seen.", "Nodule is present.", "presence")]:
            with self.subTest(source=source):
                flags = self.flags(source, claim)
                self.assertIn((field, "contradicted"), [(f["concept"], f["verdict"]) for f in flags])

    def test_equivalent_units_and_trend(self):
        self.assertFalse(self.flags("Unchanged 1.2 cm mass.", "Stable 12 mm mass."))
        self.assertFalse(self.flags("Nodule 10 mm.", "Nodule 1 cm."))

    def test_unresolved_or_missing_attribute_is_not_a_definitive_conflict(self):
        for source, claim in [
                ("Lesion 9 mm. Impression: lesion 11 mm.", "Lesion 9 mm."),
                ("Previously 15 mm.", "Lesion 12 mm."),
                ("Possible left sided mass.", "Right sided mass."),
                ("Kidney lesion.", "Kidney lesion measures 7 mm.")]:
            with self.subTest(source=source):
                self.assertEqual({f["verdict"] for f in self.flags(source, claim)}, {"insufficient"})

    def test_progress_rules_survive_incorrect_model_support(self):
        for length, claim, step in [
                (4, "Scheduled and already completed.", "performed"),
                (5, "Performed and results were reviewed.", "reviewed"),
                (6, "The examination was reviewed and the case is closed.", "closed"),
                (3, "The follow-up is complete.", "closed")]:
            with self.subTest(claim=claim):
                case, proposal = fixture()
                case["events"] = case["events"][:length]
                proposal.update(evidence_ids=proposal["evidence_ids"][:length], rationale=claim)
                result = check(case, proposal, Stub(reply(f"Q{length}")))
                self.assertEqual(result["decision"], "escalate")
                self.assertEqual(result["contradiction_checks"][0]["concept"], step)
                self.assertEqual(result["judgments"][0]["verdict"], "supported")

    def test_negated_and_planned_steps(self):
        self.assertEqual(asserted_steps("Scheduled but not yet performed."), {"scheduled"})
        self.assertEqual(asserted_steps("The result will be reviewed."), set())
        self.assertEqual(asserted_steps("The exam has not been completed."), set())
        self.assertEqual(asserted_steps("Review was completed."), {"reviewed"})

    def test_unlinked_performance_cannot_license_completion(self):
        case, proposal = fixture()
        case["events"][4]["exam_id"] = "other"
        proposal.update(rationale="The scan was performed.", target_state="scheduled")
        result = check(case, proposal, Stub(reply("Q5")))
        self.assertEqual(result["decision"], "escalate")
        self.assertEqual(result["contradiction_checks"][0]["observed_state"], "scheduled")

    def test_atomic_claim_cannot_borrow_progress_citations(self):
        case, proposal = fixture()
        proposal["claims"] = [{"text": "Clinician reviewed the exam.", "evidence_ids": ["e4"]}]
        response = reply("Q5")
        response["judgments"][0]["claim_id"] = "claim_0"
        result = check(case, proposal, Stub(response))
        self.assertEqual(result["decision"], "escalate")
        self.assertEqual(result["contradiction_checks"][0]["claim_id"], "claim_0")


class CatalogSchemaTests(unittest.TestCase):
    def test_only_current_keys_and_claims_are_allowed(self):
        from research.semantic import catalog_schema
        keys = {"Q1": {}, "Q2": {}}
        schema = catalog_schema([{"claim_id": "claim_1"}], keys)
        judgments = schema["properties"]["judgments"]
        self.assertEqual((judgments["minItems"], judgments["maxItems"]), (1, 1))
        fields = judgments["items"]["properties"]
        self.assertEqual(fields["claim_id"]["enum"], ["claim_1"])
        self.assertEqual(fields["evidence_ids"]["items"]["enum"], ["Q1", "Q2"])
        self.assertEqual(fields["evidence_ids"]["minItems"], 1)

    def test_real_but_irrelevant_citation_is_withheld(self):
        case, proposal = fixture()
        proposal["rationale"] = "The examination was performed."
        result = check(case, proposal, Stub(reply("Q3")))
        self.assertEqual(result["decision"], "escalate")
        self.assertEqual(result["contradiction_checks"][0]["reason"], "irrelevant_selected_evidence")
        self.assertEqual(check(case, proposal, Stub(reply("Q5")))["decision"], "accept")

    def test_wrong_exam_quote_cannot_substitute_for_linked_exam(self):
        case, proposal = fixture()
        case["events"].append({**case["events"][4], "exam_id": "other", "event_id": "stray"})
        proposal["evidence_ids"].append("stray")
        proposal["rationale"] = "The scan was performed."
        result = check(case, proposal, Stub(reply("Q8")))
        self.assertEqual(result["decision"], "escalate")
        self.assertEqual(result["contradiction_checks"][0]["reason"], "irrelevant_selected_evidence")

    def test_no_report_text_means_no_invented_quote(self):
        case, proposal = fixture()
        case["events"] = case["events"][:1]
        case["events"][0]["text"] = ""
        proposal.update(rationale="A nodule is present.", evidence_ids=["e0"])
        client = Stub(reply("Q1"))
        result = check(case, proposal, client)
        self.assertEqual(result["decision"], "escalate")
        self.assertEqual(client.calls, 0)
