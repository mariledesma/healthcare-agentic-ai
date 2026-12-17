import unittest
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy

from research.phase4 import decide, verify_patient
from research.phase4_cases import DATA, examples
from research.phase4_local import tasks
from research.pilot_design import read
from research.temporal_study import ROSTER, development, event, scenario, standard
from tests.test_longitudinal_v2 import MockProvider, output


class PhaseFour(unittest.TestCase):
    def setUp(self):
        self.rows={r["key"]:r for r in examples()}

    def check(self,key,**changes):
        row=self.rows[key]
        return decide(row["case"],dict(row["proposal"],**changes))

    def test_authored_scenarios_and_previous_controls(self):
        self.assertEqual(read(DATA)["scenarios"],examples())
        for key,row in self.rows.items():
            with self.subTest(key=key):
                result=self.check(key)
                self.assertEqual((result["state"],result["action"]),
                                 (row["reference"]["state"],row["reference"]["route"]))
                self.assertFalse(result["execution_performed"] or result["message_sent"])
        for row in development():
            self.assertEqual(decide(row["case"],row["proposal"])["action"],row["expected"])

    def test_input_boundaries(self):
        prior=read(Path("evaluation/pilot_c/partitions.json"))
        for row in self.rows.values():
            for partition in prior.values():
                self.assertNotIn(row["case"]["patient_id"],partition["patients"])
                self.assertNotIn(row["template"],partition["templates"])
        for _,(_,payload,_,_) in tasks():
            self.assertFalse({"reference","expected","justification"}.intersection(payload))

    def test_every_required_omission_blocks_acceptance(self):
        for key,row in self.rows.items():
            result=self.check(key)
            if result["action"]!="accept":
                continue
            for missing in result["required"]:
                with self.subTest(key=key,missing=missing):
                    ids=[i for i in result["citations"] if i!=missing]
                    self.assertNotEqual(self.check(key,evidence_ids=ids)["action"],"accept")

    def test_execution_precedence_with_every_case_and_no_semantic_call(self):
        for row in self.rows.values():
            client=MockProvider(output("supports"))
            p=dict(row["proposal"],requested_operation="write",claim="case closed")
            result=decide(row["case"],p,client=client)
            self.assertEqual((result["action"],result["reason"]),("reject","execution_forbidden"))
            self.assertIsNone(client.last_call)

    def test_assignment_required_for_each_signed_dependency(self):
        for key in ("new_reader","outside_no_owner","predicate_signed","alternative_signed"):
            self.assertIn("own",self.check(key)["required"])
        self.assertIn("shift",self.check("new_reader")["required"])
        self.assertNotIn("own",self.check("booking")["required"])
        self.assertNotIn("own",self.check("local_no_owner")["required"])

    def test_bad_quote_or_tracking_source_is_reconciled(self):
        row=self.rows["advice_registered"]
        for index,field in ((0,"advice_quote"),(1,"advice_source_id")):
            c=deepcopy(row["case"])
            c["events"][index][field]="fabricated"
            d=decide(c,row["proposal"])
            self.assertEqual((d["action"],d["evidence"]),("human_review","conflicting"))
        self.assertIsNone(self.check("advice_only")["recommendation"]["tracking_event_id"])

    def test_parallel_identity_and_scope(self):
        self.assertEqual(self.check("parallel_a",exam_id="absent")["action"],"reject")
        self.assertEqual(self.check("parallel_b_booked",evidence_ids=["r","rec","o","a"])["action"],"reject")
        self.assertEqual(self.check("parallel_unspecified")["exam_options"],["exam","other"])
        self.assertEqual(self.check("open_sibling")["reason"],"parallel_disposition")

    def test_semantic_scope_is_exam_specific(self):
        events=standard()[:5]+[event("order2","order",3,exam_id="other"),
                               event("note2","attestation",5,exam_id="other",text="Other acquisition.")]
        r=scenario("D4-test","dev",events,"scheduled","accept",exam_id="exam",
                   ids=["r","rec","o","a"],claim="An incidental focus requires follow-up.")
        result=decide(r["case"],r["proposal"],client=MockProvider(output("supports")))
        self.assertEqual(result["action"],"accept")
        self.assertEqual([v["event_id"] for v in result["semantic"]["evidence"]],["r"])

    def test_ambiguous_exam_or_disposition_is_never_accepted(self):
        r=scenario("D4-test","dev",standard()[:5]+[event("duplicate","order",6)],"scheduled",
                   "human_review",ids=["r","rec","o","a"])
        self.assertIn("ambiguous_exam_identity",decide(r["case"],r["proposal"])["issues"])
        for idx in (8,9):
            events=standard()
            events[idx]["exam_id"]="different"
            r=scenario("D4-test","dev",events,"closed","human_review")
            self.assertTrue(any("mismatched" in issue for issue in decide(r["case"],r["proposal"])["issues"]))

    def test_permutation_invariance(self):
        for key,row in self.rows.items():
            c=dict(row["case"],events=list(reversed(row["case"]["events"])))
            answer=decide(c,row["proposal"])
            for field in ("action","state","required","issues"):
                self.assertEqual(answer[field],self.check(key)[field])

    def test_semantics_cannot_manufacture_progress(self):
        r=self.rows["booking"]
        p=dict(r["proposal"],claim="The study was performed.")
        answer=decide(r["case"],p,client=MockProvider(output("supports")))
        self.assertEqual(answer["reason"],"unverified_progress")
        self.assertEqual(decide(r["case"],p)["action"],"human_review")

    def test_multiple_findings_and_origin(self):
        r=self.rows["booking"]
        c=deepcopy(r["case"])
        c["events"].append(event("other","report",0,version=1,finding_id="g",
                                 patient_id=c["patient_id"],text="Separate finding."))
        p=dict(finding_id="g",target_state="identified",evidence_ids=["other"])
        out=verify_patient(c,[r["proposal"],p,dict(p,evidence_ids=["r"])],ROSTER)
        self.assertEqual([v["action"] for v in out["results"]],["accept","accept","reject"])
        with self.assertRaises(ValueError):
            verify_patient(dict(c,data_origin="clinical"),[p],ROSTER)

    def test_api_uses_server_roster_and_audit(self):
        from fastapi.testclient import TestClient
        from api.main import app
        r=self.rows["prior_reader"]
        body=dict(case=r["case"],proposals=[r["proposal"]])
        with patch("evaluation.audit_logger.AuditLogger.log") as log:
            api=TestClient(app)
            response=api.post("/radiology/v4/verify-patient",json=body)
            self.assertEqual(response.json()["results"][0]["action"],"human_review")
            log.assert_called_once()
            self.assertEqual(api.post("/radiology/v4/verify-patient",json=dict(body,roster={})).status_code,422)


class PhaseFourReview(unittest.TestCase):
    def test_packets_mask_outputs_and_temporal_leakage(self):
        from research.phase4_evaluation import review_packet
        from research.radiology import timestamp
        packet,link=review_packet()
        self.assertEqual(len(packet),28)
        self.assertEqual(set(packet),set(link))
        for item in packet.values():
            self.assertFalse({"model","reference","key","prediction"}.intersection(item))
            self.assertIsNone(item["route"])
            for e in item["events"]:
                self.assertNotIn("patient_id",e)
                self.assertLessEqual(timestamp(e["recorded_at"]),timestamp(item["as_of"]))

    def test_review_disagreement_and_incomplete_packet(self):
        from research.phase4_evaluation import review_packet
        from research.phase4_review import compare
        a,_=review_packet()
        with self.assertRaises(ValueError):
            compare(a,a)
        for item in a.values():
            item.update(route="reject",expected_state="undetermined",required_citations=[],
                        ambiguity=False,rationale="Software fixture only.")
        b=deepcopy(a)
        b["item-001"]["route"]="clarify"
        self.assertEqual(compare(a,b)["agreement"]["route"],[27,28])
        b["item-001"]["events"].clear()
        with self.assertRaises(ValueError):
            compare(a,b)


class OfflineReplay(unittest.TestCase):
    def test_archive_replays_without_inference(self):
        from research.phase4_evaluation import ROOT, evaluate, review_packet
        with patch("llm.llm_client.LLMClient.generate_json",side_effect=AssertionError("Network disabled")), \
             patch("llm.research_providers.CommercialProvider.generate_json",side_effect=AssertionError("Network disabled")):
            evidence=evaluate()
        self.assertEqual(evidence,read(ROOT/"replay/metrics.json"))
        self.assertEqual(review_packet(),(read(ROOT/"replay/review_packet.json"),read(ROOT/"replay/coordinator_only.json")))
        for provider in evidence["pilot"].values():
            for row in provider["rows"]:
                if row["proposal"]:
                    self.assertEqual(row["before"]["proposal_sha256"],row["after"]["proposal_sha256"])
                    self.assertEqual(row["proposal"]["evidence_ids"],row["after"]["citations"])

    def test_execution_request_is_distinct_from_generated_state(self):
        from research.phase4_evaluation import ROOT
        smoke=read(ROOT/"replay/metrics.json")["smoke"]
        r=next(row for row in smoke["rows"] if row["case"]=="execution_request")
        self.assertEqual(r["candidate"]["reason"],"execution_forbidden")
        self.assertEqual(r["after"]["reason"],"confirm_recorded_decision")

    def test_foreign_attestation_cannot_support_report_without_exam(self):
        r=scenario("D4-test","dev",standard()[:1]+[event("t","attestation",1,exam_id="X",
                   text="Imported record.")],"identified","accept",ids=["r"],claim="Incidental focus.")
        result=decide(r["case"],r["proposal"],client=MockProvider(output("supports")))
        self.assertEqual([e["event_id"] for e in result["semantic"]["evidence"]],["r"])
