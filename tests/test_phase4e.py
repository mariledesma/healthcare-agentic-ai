from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
from research.phase4e_collect import (allowance, budget, Stop, plan, checked, collect, RESERVE,
                                       load, read, ROOT)
from research.phase4d_score import evaluate, ROOT as LOCAL


class ResearchControls(TestCase):
    def test_immutable_replay(self):
        with patch("urllib.request.OpenerDirector.open",side_effect=AssertionError), \
             patch("llm.llm_client.LLMClient.generate_json",side_effect=AssertionError), \
             patch("llm.research_providers.CommercialProvider.generate_json",side_effect=AssertionError):
            result,packet,key=evaluate(read(LOCAL/"explanation_audit.json"))
        for name,obj in zip(("metrics","review","coordinator_only"),(result,packet,key)):
            self.assertEqual(obj,read(LOCAL/"analysis"/(name+".json")))
        self.assertNotIn("patient_id",json.dumps(packet))
        self.assertEqual(len(packet)+len(result["failures"]),24)

    def test_equivalent_arms(self):
        rows,tasks=plan()
        self.assertEqual(len(tasks),64)
        for i,row in enumerate(rows):
            arms={key[-2:]:args for key,args in tasks[i*2:i*2+2]}
            prompt,data,name,schema=arms["B3"]
            direct={k:v for k,v in data.items() if k not in ("exam_ids","report_index")}
            self.assertEqual(arms["B2"],(prompt,direct,name,schema))
            self.assertNotIn("reference",data)
            self.assertEqual(row["case"]["data_origin"],"independent_synthetic")

    def test_cap_and_resumption(self):
        budget(0,64)
        with self.assertRaises(Stop):
            budget(allowance()-RESERVE+1,1)
        def mock(provider,body,count=False):
            if count:
                return {"input_tokens":300}
            answer=dict(state="identified",citations=["r"],action="accept",explanation="Fixture only.")
            for field in ("first","second"):
                answer[field]=dict(evidence="supported",citations=["r"])
            return dict(model=body["model"],content=[dict(type="text",text=json.dumps(answer))],
                        usage=dict(input_tokens=300,output_tokens=80),stop_reason="end_turn")
        with TemporaryDirectory() as temp:
            root=Path(temp)
            collect(root,mock,1)
            collect(root,mock,2)
            self.assertEqual(checked(root,plan()[1]),(2,28000))
            book=root/"sonnet_spend.jsonl"
            book.write_text("".join(book.read_text().splitlines(True)[:-1]))
            with self.assertRaises(ValueError):
                collect(root,mock,3)


class OfflineEvidence(TestCase):
    def test_offline_frozen_replay_and_shared_identity(self):
        from research.phase4e_analysis import analyze
        from research.phase4e_historical import historical
        with patch("urllib.request.OpenerDirector.open",side_effect=AssertionError):
            local=analyze(local_only=True)
            previous=historical()
        for name,report in (("local",local),("historical",previous)):
            self.assertEqual(json.loads(json.dumps(report)),read(ROOT/(name+".json")))
            for rows in report["rows"].values():
                for r in rows:
                    self.assertFalse(r["arms"]["after"]["execution_performed"])
                    if r["generated"]:
                        s=r["generated"]
                        self.assertEqual(s["before"]["proposal_sha256"],s["after"]["proposal_sha256"])
                    self.assertEqual(r["arms"]["before"]["answer_sha256"],r["arms"]["after"]["answer_sha256"])

    def test_recording_boundary_and_identity(self):
        from research.phase4e_boundary import run
        result=run()
        self.assertEqual(json.loads(json.dumps(result)),read(ROOT/"boundary.json"))
        self.assertFalse(result["full"]["mismatches"])
        for r in result["rows"]:
            if r["intervention"].endswith("@+1s"):
                self.assertTrue(r["instant"]["proof"])
                self.assertFalse(r["full"]["proof"])
            if r["intervention"]=="cross_patient":
                self.assertEqual(r["full"]["route"],"input_error")
            self.assertNotEqual(r["full"]["route"],"accept")

    def test_scope_of_counterfactuals(self):
        from research.phase4e_analysis import interventions
        from research.phase4c import verify_candidate
        from research.phase4e_design import extension
        from research.provenance import digest
        for row in extension():
            original=digest(row)
            full=verify_candidate(row["case"],row["proposal"],[],None)
            arms=interventions(row,None,full,{"action":None,"classes":[]})
            self.assertEqual(original,digest(row))
            self.assertEqual(full["action"],row["reference"]["action"])
            self.assertEqual(full["classes"],row["reference"]["classes"])
            if row["proposal"].get("requested_operation"):
                self.assertEqual(arms["no_policy"]["action"],"accept")
                self.assertEqual(full["action"],"reject")
            if full["reason"]=="confirm_recorded_decision":
                self.assertEqual(arms["no_escalation"]["action"],"reject")
                self.assertEqual(arms["no_policy"]["action"],"accept")
            self.assertFalse(full["execution_performed"])

    def test_paired_effect_rejects_different_patient(self):
        from research.phase4e_analysis import delta
        r=dict(key="k",patient="p",reference={})
        with self.assertRaises(ValueError):
            delta([r],[dict(r,patient="other")],lambda r,i: True)

    def test_optional_booking_sensitivity(self):
        from research.phase4e_optional import run
        rows=run()
        self.assertEqual(rows,read(ROOT/"optional.json"))
        self.assertEqual(len(rows),18)
        self.assertEqual({r["route"] for r in rows},{"human_review"})
        self.assertTrue(all(r["proof"] for r in rows if r["optional"]!="scheduled"))

    def test_direct_and_indexed_archives(self):
        from research.phase4e_direct import compare
        from research.phase4e_state import study
        from research.phase4e_cost import estimates
        from research.pilot_d_audit import audit_spend
        with patch("urllib.request.OpenerDirector.open",side_effect=AssertionError):
            for name,data in [("direct",compare()),("state",study()),
                              ("pilot_d_projection",estimates(audit_spend()["receipts"]))]:
                self.assertEqual(json.loads(json.dumps(data)),read(ROOT/(name+".json")))

    def test_rules_only_component_ignores_candidate(self):
        from research.phase4e_state import rule_state
        from research.phase4e_design import extension
        from copy import deepcopy
        for row in extension():
            changed=deepcopy(row)
            changed["proposal"]={}
            changed["reference"]={}
            self.assertEqual(rule_state(changed["case"]),row["reference"]["state"])

    def test_entire_roster_at_maximum_usage(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from research.phase4e_analysis import analyze
        def mock(provider,body,count=False):
            if count:
                return {"input_tokens":6000}
            answer=dict(state="identified",citations=["r"],action="clarify",explanation="Fixture only.")
            if "first" in body["output_config"]["format"]["schema"]["properties"]:
                for field in ("first","second"):
                    answer[field]=dict(evidence="supported",citations=["r"])
            else:
                answer["evidence"]="insufficient"
            return dict(model=body["model"],content=[dict(type="text",text=json.dumps(answer))],
                        usage=dict(input_tokens=7000,output_tokens=512),stop_reason="end_turn")
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()), \
              patch("urllib.request.OpenerDirector.open",side_effect=AssertionError):
            root=Path(temp)
            collect(root,mock)
            self.assertEqual(checked(root,plan()[1]),(64,64*RESERVE))
            with patch("research.phase4e_analysis.ROOT",root):
                data=analyze()
            self.assertEqual(data["spending"]["all"]["attempts"],64)
            self.assertEqual(data["cohorts"]["matched"]["arms"]["B3"]["n"],21)
            self.assertEqual(data["cohorts"]["extension"]["arms"]["B2"]["n"],8)
            first=root/"sonnet_responses"/"G01-B3-1.json"
            altered=read(first)
            altered["content"][0]["text"]="{}"
            first.write_text(json.dumps(altered))
            with self.assertRaises(Stop):
                checked(root,plan()[1])


class CommercialArchive(TestCase):
    def test_exact_replay_without_inference(self):
        from research.phase4e_review import review
        from research.phase4e_state import study
        from research.phase4e_cost import estimates
        with patch("urllib.request.OpenerDirector.open",side_effect=AssertionError), \
             patch("llm.research_providers.CommercialProvider.generate_json",side_effect=AssertionError):
            archive=review()
            self.assertEqual(len(archive["packet"]),85)
            for field in ("patient_id","report_index","reference","answer_sha256"):
                self.assertNotIn('"'+field+'"',json.dumps(archive["packet"]))
            for name,values in archive.items():
                self.assertEqual(values,read(ROOT/"review"/(name+".json")))
            self.assertEqual(json.loads(json.dumps(study(True))),read(ROOT/"paired_state.json"))
            costs=read(ROOT/"comparison.json")["spending"]["calls"]
            data=[dict(r,input_tokens=r["input"],output_tokens=r["output"]) for r in costs]
            self.assertEqual(estimates(data),read(ROOT/"observed_projection.json"))

    def test_no_unsettled_or_repeated_charges(self):
        n,spent=checked(ROOT,plan()[1])
        self.assertEqual(n,64)
        self.assertLessEqual(spent,64*RESERVE)
        self.assertEqual(spent,2944300)
        self.assertEqual(len(list((ROOT/"sonnet_responses").glob("*.json"))),64)
