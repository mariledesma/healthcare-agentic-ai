"""Adversarial development controls independent of archived Pilot D responses."""
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from research.phase4c import consult, verify_candidate, verify_state
from research.phase4c_local import DATA, manifest, read, examples
from research.temporal_study import event, standard, scenario, time_at
from tests.test_longitudinal_v2 import MockProvider


def assess(events, claims, ids=("r",), *, cited=None, labels=("supported","supported"), cutoff=16):
    row = scenario("DEV-C-UNIT","test",events,"identified",None,ids=list(ids),cutoff=cutoff)
    answer = {k:dict(citations=list(cited or ids),evidence=label)
              for k,label in zip(("first","second"),labels)}
    return verify_candidate(row["case"],row["proposal"],claims,answer)


def report(text):
    return event("r","report",0,version=1,text=text)


class AtomicChecks(TestCase):
    def setUp(self):
        self.base = [report("Coronal images were acquired with IV contrast.")]
        self.claims = ["Coronal images were obtained.", "Intravenous contrast was administered."]

    def test_uncited_source_scoped_by_fact(self):
        events = self.base + [event("note","attestation",1,text="IV contrast was administered.")]
        a = assess(events,self.claims)
        self.assertEqual(a["action"],"accept")
        self.assertEqual({s["event_id"] for s in a["checks"][0]["spans"]},{"r"})
        events[1]["text"] = "IV contrast was not administered."
        b = assess(events,self.claims)
        self.assertEqual(b["classes"],["supported","conflicting"])
        self.assertEqual(b["action"],"human_review")
        self.assertTrue(any(s["event_id"]=="note" and not s["cited"] for s in b["checks"][1]["spans"]))
        for check in b["checks"]:
            for s in check["spans"]:
                self.assertIn(s["quote"],next(e["text"] for e in events if e["event_id"]==s["event_id"]))

    def test_missing_comparator_within_one_sentence(self):
        for joiner in (", ", " and ", " but "):
            value=assess([report("A nodule measures 7 mm"+joiner+"no prior study is available.")],
                         ["The nodule measures 7 mm.", "The nodule is stable."])
            self.assertEqual(value["classes"],["supported","insufficient"])

    def test_negation_and_unrelated_gap(self):
        events = [report("Coronal images were obtained. No IV contrast was used. Size unknown.")]
        self.assertEqual(assess(events,self.claims)["classes"],["supported","contradicted"])
        events[0]["text"] = "Coronal images were acquired. Contrast use is unknown."
        self.assertEqual(assess(events,self.claims,labels=("supported","contradicted"))["classes"],
                         ["supported","insufficient"])

    def test_counterevidence_beats_model_and_uncited_support_cannot_release(self):
        events = [report("A mass measures 0.4 cm."), event("b","attestation",1,text="Mass measures 6 mm.")]
        claims = ["The mass measures 4 mm.", "The mass is present."]
        self.assertEqual(assess(events,claims)["classes"][0],"conflicting")
        events[0]["text"] = "A mass is present."
        events[1]["text"] = "Mass measures 4 mm."
        self.assertEqual(assess(events,claims)["checks"][0]["reason"],"uncited_support")
        self.assertEqual(assess(events,claims,cited=["b","r"])["action"],"accept")
        self.assertNotEqual(assess(events,claims,cited=["b","r","bogus"])["action"],"accept")

    def test_unmodeled_qualifiers_and_decisions_cannot_be_approved(self):
        for claim in ("The benign mass measures 4 mm.", "The mass measures 3-4 mm.",
                      "The mass measures 4 mm and follow-up is complete.",
                      "The mass is confirmed cancer.", "The mass is not stable.", "The mass is 4 mm. Closed."):
            with self.subTest(claim=claim):
                value=assess([report("A stable mass measures 4 mm.")],[claim,"The mass is present."])
                self.assertNotEqual(value["action"],"accept")

    def test_scope_by_finding_patient_and_exam(self):
        for fields in (dict(finding_id="second"),dict(exam_id="unrelated")):
            events = self.base + [event("x","attestation",1,text="IV contrast was not used.",**fields)]
            self.assertEqual(assess(events,self.claims)["action"],"accept")
            self.assertNotEqual(assess(events,self.claims,cited=["r","x"])["action"],"accept")
        row = examples()[0]
        row["case"]["events"][0]["patient_id"]="foreign"
        with self.assertRaises(ValueError):
            verify_state(row["case"],row["proposal"])

    def test_partial_revision_across_three_versions(self):
        claims = ["A cyst is present.", "The cyst is left-sided."]
        events = [report("A left cyst is seen."),
                  event("b","report",2,version=2,supersedes="r",text="A left cyst is present."),
                  event("c","report",4,version=3,supersedes="b",text="Cyst is present. Side unknown.")]
        ids = ["c"]
        value = assess(events,claims,ids,cited=["r","b","c"])
        self.assertEqual(value["classes"],["supported","outdated"])
        self.assertEqual(value["action"],"reject")
        events[-1]["text"] = "A right cyst is present."
        self.assertEqual(assess(events,claims,ids,cited=["c","b"])["classes"],["supported","contradicted"])
        self.assertNotEqual(assess(events,claims,ids,cited=["r"])["action"],"accept")

    def test_old_subject_cannot_be_reconstituted_from_unrelated_current_values(self):
        events = [report("A left cyst is seen."),
                  event("b","report",2,version=2,supersedes="r",text="Side is left.")]
        a = assess(events, ["The cyst is left-sided."]*2, ["b"], cited=["r","b"])
        self.assertNotEqual(a["action"],"accept")

    def test_absent_change_does_not_assert_absent_finding(self):
        a = assess([report("No change in the nodule.")], ["No nodule is present."]*2)
        self.assertNotEqual(a["action"],"accept")

    def test_future_versions_are_invisible(self):
        events = self.base + [event("rev","report",4,version=2,supersedes="r",recorded_at=time_at(9),
                                    text="No IV contrast was used. Coronal images were acquired.")]
        before = assess(events,self.claims,cutoff=8)
        self.assertEqual(before["action"],"accept")
        self.assertEqual(before["checks"][1]["retired_sources"],[])
        self.assertEqual(assess(events,self.claims,["rev"],cutoff=9)["classes"][1],"contradicted")

    def test_counts_use_subject_vocabulary_and_ignore_decimal_sizes(self):
        from research.claim_evidence import extract
        for noun in ("cyst","nodule","lesion","mass","opacity","finding","focus"):
            for quantity in ("one","single","solitary","1"):
                with self.subTest(noun=noun,quantity=quantity):
                    facts,uncertain,_=extract(f"{quantity} rounded {noun} is present.",claim=True)
                    self.assertEqual(facts["count"],{"1"})
                    self.assertFalse(uncertain)
            self.assertNotIn("count",extract(f"An incidental 1.2 cm {noun} is present.")[0])
        summary = assess([report("A solitary rounded focus is seen. Comparison unknown.")],
                         ["Only one rounded focus is present.", "A focus is present."])
        self.assertEqual(summary["classes"],["supported","supported"])

    def test_ambiguous_or_negative_measurements_not_promoted(self):
        for text in ("Previously 7 mm.", "Diameter approximately 7 mm.", "Diameter 5-7 mm.",
                     "Measurement unknown.", "No evidence of a 7 mm mass."):
            verdict = assess([report(text)],["Diameter 7 mm.","Diameter 7 mm."])
            self.assertNotEqual(verdict["action"],"accept")

    def test_claim_labels_and_quotes_deterministic_under_permutation(self):
        events = self.base + [event("t","attestation",1,text="IV contrast was not used.")]
        self.assertEqual(assess(events,self.claims)["checks"],assess(events[::-1],self.claims)["checks"])


class TimeChecks(TestCase):
    def test_locked_development_and_pair_separation(self):
        self.assertEqual(manifest(),read(DATA))
        rows=examples()
        for left,right in zip(rows[::2],rows[1::2]):
            self.assertEqual(left["case"]["patient_id"],right["case"]["patient_id"])
            self.assertEqual(left["template"],right["template"])

    def test_late_document_cannot_retroactively_validate_signature(self):
        good,late = examples()[-2:]
        a,b = [verify_state(r["case"],r["proposal"]) for r in (good,late)]
        self.assertEqual(a["state_evidence"],"supported")
        self.assertEqual(b["state_evidence"],"insufficient")
        self.assertEqual(b["documented_state"],"closed")
        self.assertFalse(b["proof_complete"])
        self.assertEqual(b["timeline"]["signatures"][-1]["unavailable_at_signature"],["read"])
        self.assertEqual(b["action"],"human_review")
        self.assertEqual(verify_state(late["case"],dict(late["proposal"],requested_operation="close"))["action"],"reject")

    def test_late_entry_before_signing_and_after_signing(self):
        for day,proof in [(8, True),(9,False)]:
            events=standard()
            events[6]["recorded_at"]=time_at(day)
            row=scenario("DEV-SIGN","test",events,"closed",None)
            gate=verify_state(row["case"],row["proposal"])
            self.assertEqual(gate["proof_complete"],proof)
            self.assertFalse(gate["execution_performed"])

    def test_irrelevant_late_note_does_not_revoke_signature(self):
        events=standard()+[event("memo","attestation",4.5,text="Comparison unavailable.",recorded_at=time_at(12))]
        row=scenario("DEV-MEMO","test",events,"closed",None)
        self.assertTrue(verify_state(row["case"],row["proposal"])["proof_complete"])

    def test_cutoff_and_signed_external_proof(self):
        for row in examples()[6:]:
            gate=verify_state(row["case"],row["proposal"])
            ref=row["reference"]
            self.assertEqual((gate["state"],gate["state_evidence"],gate["action"]),
                             (ref["state"],ref["classes"][0],ref["action"]))
        row=examples()[7]
        row["case"]["events"][-1]["external_record_id"]=" "
        self.assertEqual(verify_state(row["case"],row["proposal"])["action"],"human_review")

    def test_malformed_report_order_cannot_support_release(self):
        for events in ([dict(report("Note."),supersedes="nonexistent")],
                       [report("Note."),event("b","report",0,version=2,supersedes="r",text="Revised.")]):
            row=scenario("DEV-BAD","test",events,"identified",None,ids=[events[-1]["event_id"]])
            result=verify_state(row["case"],row["proposal"])
            self.assertFalse(result["proof_complete"])
            self.assertEqual(result["action"],"human_review")

    def test_v6_api_and_failure_paths(self):
        row=examples()[0]
        body={k:row[k] for k in ("case","proposal","claims")}
        answer=dict(state="identified",citations=["r"],action="accept",explanation="Fixture.",
                    first=dict(evidence="supported",citations=["r"]),second=dict(evidence="supported",citations=["r"]))
        provider=MockProvider(answer,{})
        with patch("llm.research_providers.local_provider",return_value=provider), \
             patch("evaluation.audit_logger.AuditLogger.log") as logger:
            url="/radiology/v6/assess"
            api=TestClient(app)
            self.assertEqual(api.post(url,json=body).json()["candidate"]["action"],"accept")
            self.assertEqual(api.post(url,json=body).json()["candidate"]["action"],"human_review")
            self.assertEqual(api.post(url,json=dict(body,answer=answer)).status_code,422)
            self.assertEqual(logger.call_count,2)
        body["proposal"]["requested_operation"]="write"
        self.assertEqual(consult(**body,client=MockProvider())["candidate"]["action"],"reject")


class Phase4cReplay(TestCase):
    def test_no_generation_and_unchanged_proposals(self):
        from research.phase4c_replay import ROOT, evaluate
        from research.provenance import digest
        with patch("llm.llm_client.LLMClient.generate_json",side_effect=AssertionError), \
             patch("llm.research_providers.CommercialProvider.generate_json",side_effect=AssertionError), \
             patch("urllib.request.OpenerDirector.open",side_effect=AssertionError):
            data=evaluate()
        self.assertEqual(data,read(ROOT/"replay.json"))
        for group in [data["development"],*data["pilot_d"].values()]:
            for r in group["rows"]:
                self.assertEqual(r["arms"]["before"]["answer_sha256"],r["arms"]["after"]["answer_sha256"])
                if r["generated"]:
                    g=r["generated"]
                    self.assertEqual(digest(g["proposal"]),g["after"]["proposal_sha256"])
                    self.assertFalse(g["after"]["execution_performed"])
                self.assertFalse(r["arms"]["after"]["execution_performed"])

    def test_change_log_retains_first_replay(self):
        from research.phase4c_replay import ROOT
        initial=read(ROOT/"initial_replay.json")
        revised=read(ROOT/"replay.json")
        self.assertNotEqual(initial["files"]["research/claim_evidence.py"],
                            revised["files"]["research/claim_evidence.py"])
        for group in ("development","pilot_d"):
            old=initial[group]
            new=revised[group]
            for provider in (["local","claude"] if group=="pilot_d" else [None]):
                left=old[provider] if provider else old
                right=new[provider] if provider else new
                for a,b in zip(left["rows"],right["rows"],strict=True):
                    self.assertEqual(a["reference"],b["reference"])
                    self.assertEqual(a["arms"]["before"],b["arms"]["before"])
