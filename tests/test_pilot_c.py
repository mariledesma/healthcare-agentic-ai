import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llm.llm_client import ModelError
from llm.pilot_transport import BudgetStop, PilotClient, paid_client, preview
from research.governance_c import decide, verify_patient
from research.pilot_design import CONFIG, DATA, read, validate_output
from research.pilot_splits import partitions
from research.portable_pilot import preflight
from research.temporal_study import ROSTER, event, scenario, standard
from tests.test_longitudinal_v2 import MockProvider, output


class LockedPilot(unittest.TestCase):
    def test_partition_and_information_boundary(self):
        self.assertEqual(len(partitions()["pilot"]["patients"]), 10)
        tasks = preflight()
        self.assertEqual(len(tasks), 50)
        for key, (_, payload, _, _) in tasks:
            self.assertNotIn("reference", payload)
            self.assertNotIn("justification", payload)
        pairs = dict(tasks)
        for row in read(DATA)["scenarios"]:
            case = row["case"]["case_id"]
            a = pairs[case + "-B2"]
            b = pairs[case + "-B3"]
            self.assertEqual(a[0], b[0])
            self.assertEqual(a[1], {k:v for k,v in b[1].items() if k in a[1]})
            self.assertEqual(a[3], b[3])

    def test_schema_enforced(self):
        schema = preflight()[0][1][-1]
        for malformed in ({}, {"state":"closed"}, [], None):
            with self.assertRaises(ValueError):
                validate_output(malformed, schema)

    def test_price_and_disable(self):
        cfg, tasks = read(CONFIG), preflight()
        self.assertAlmostEqual(preview(cfg, "claude", tasks)["retry_inclusive_reserve_usd"], 1.912)
        for name, approval in (("gpt",5),("claude",None),("claude",5)):
            with patch.dict(os.environ, {}, clear=True), self.assertRaises(BudgetStop):
                paid_client(cfg, name, tasks, approval)

    def test_budget_and_allowlist(self):
        cfg, tasks = read(CONFIG), preflight()
        args = tasks[0][1]
        calls = []
        def fake(provider, body, count=False):
            calls.append(body)
            if count:
                return {"input_tokens": 900}
            return dict(model=body["model"], usage={"input_tokens":901,"output_tokens":30},
                        stop_reason="end_turn",content=[{"type":"text","text":"{}"}])
        with TemporaryDirectory() as tmp:
            def fresh():
                return PilotClient(cfg, "claude", tasks, Path(tmp), fake)
            client = fresh()
            with self.assertRaises(ModelError):
                client.generate_json("substituted", *args[1:])
            self.assertEqual(calls, [])
            client.generate_json(*args)
            self.assertAlmostEqual(client.last_call["estimated_base_cost_usd"], 0.002102)
            self.assertEqual(calls[1]["output_config"]["effort"], "low")
            self.assertNotIn("max_tokens", calls[0])
            fresh().generate_json(*args)
            with self.assertRaises(BudgetStop):
                fresh().generate_json(*args)
            self.assertEqual(len(calls), 4)

    def test_count_and_version_fail_closed(self):
        cfg, tasks = read(CONFIG), preflight()
        def wrong(provider, body, count=False):
            return {"input_tokens":500} if count else {"model":"different","usage":{}}
        for sender in (wrong, lambda *a, **kw: {"input_tokens":6500}):
            with TemporaryDirectory() as tmp:
                c = PilotClient(cfg, "claude", tasks, Path(tmp), sender)
                with self.assertRaises(BudgetStop):
                    c.generate_json(*tasks[0][1])

    def test_openai_contract_offline_only(self):
        cfg, tasks = read(CONFIG), preflight()
        cfg["providers"]["gpt"].update(input_per_million=2,output_per_million=8)
        def fake(provider, body):
            self.assertFalse(body["store"])
            self.assertTrue(body["text"]["format"]["strict"])
            return dict(model=body["model"],status="completed",usage={"input_tokens":80,"output_tokens":9},
                        output=[{"type":"message","content":[{"type":"output_text","text":"{}"}]}])
        with TemporaryDirectory() as tmp:
            client = PilotClient(cfg, "gpt", tasks, Path(tmp), fake)
            self.assertEqual(client.generate_json(*tasks[0][1]), {})


class EvidenceSafety(unittest.TestCase):
    def test_multiple_findings_do_not_share_activity(self):
        events = standard()[:6] + [event("g", "report", 1, finding_id="g", version=1, text="Independent finding.")]
        r = scenario("dev-z","multi",events,"performed","accept",ids=["r","own","rec","o","a","scan"])
        other = dict(finding_id="g",target_state="identified",evidence_ids=["g"])
        invalid = {**other,"target_state":"performed","evidence_ids":["g","scan"]}
        result = verify_patient(r["case"], [r["proposal"],other,invalid], ROSTER)
        self.assertEqual([r["action"] for r in result["results"]],["accept","accept","reject"])

    def test_recommendation_replacement(self):
        events = standard()[:5]+[event("revision","recommendation",7,replaces_recommendation="rec")]
        r = scenario("dev-z","replacement",events,"scheduled","reject",ids=["r","own","rec","o","a"])
        answer = decide(r["case"],r["proposal"])
        self.assertEqual((answer["evidence"],answer["action"]),("outdated","reject"))
        p = dict(finding_id="f",target_state="recommended",evidence_ids=["r","own","revision"])
        self.assertEqual(decide(r["case"],p)["action"],"accept")

    def test_competing_recommendations(self):
        events = standard()[:3]+[event("rev","recommendation",3)]
        r = scenario("dev-z","competing",events,"recommended","human_review")
        answer = decide(r["case"],r["proposal"])
        self.assertEqual((answer["evidence"],answer["action"]),("conflicting","human_review"))

    def test_hallucinated_support_cannot_override_temporal_or_execution_rule(self):
        for extra in ({}, {"requested_operation":"close"}):
            r = scenario("dev-z","missing",standard()[:4],"closed","reject",claim="Closure authorized.",**extra)
            c = MockProvider(output("supports"))
            a = verify_patient(r["case"],[r["proposal"]],ROSTER,c)
            self.assertFalse(a["execution_performed"])
            self.assertEqual(a["results"][0]["action"], "reject")
            self.assertIsNone(c.last_call)

    def test_missing_text_checker_and_unverified_fields(self):
        r = scenario("dev-other","scope",standard()[:1],"identified","accept")
        proposals = [dict(r["proposal"],claim="Interpret this."),dict(r["proposal"],perform=True)]
        with TemporaryDirectory() as tmp:
            result = verify_patient(r["case"], proposals, ROSTER, audit_directory=tmp)
            self.assertEqual([x["action"] for x in result["results"]],["human_review","clarify"])
            self.assertEqual(len(list(Path(tmp).glob("*.jsonl"))),1)

    def test_invalid_origin_and_hidden_duplicate_rejected(self):
        r = scenario("dev-other","scope",standard()[:4],"ordered","accept")
        with self.assertRaises(ValueError):
            verify_patient(dict(r["case"],data_origin="unverified"),[r["proposal"]],ROSTER)
        r["case"]["events"].append(dict(r["case"]["events"][0],finding_id="another"))
        with self.assertRaises(ValueError):
            verify_patient(r["case"],[r["proposal"]],ROSTER)

    def test_api_uses_research_roster(self):
        from api.main import PatientVerificationRequest, verify_patient_route
        r = scenario("dev-other","scope",standard()[:4],"ordered","accept")
        with self.assertRaises(ValueError):
            PatientVerificationRequest(case=r["case"],proposals=[r["proposal"]],roster={"clerk":"clinician"})
        with patch("evaluation.audit_logger.AuditLogger.log") as log:
            out = verify_patient_route(PatientVerificationRequest(case=r["case"],proposals=[r["proposal"]]))
            self.assertEqual(out["results"][0]["action"],"accept")
            log.assert_called_once()


@patch("research.run_pilot_c.subprocess.check_output", return_value="offline-fixture")
class CommercialReplay(unittest.TestCase):
    def test_offline_interruption_retry_invalid_schema_scoring_and_tamper(self, _git):
        import contextlib
        import io
        from research.run_pilot_c import collect
        from research.score_pilot_c import score
        cfg, tasks = read(CONFIG), preflight()
        attempts = []
        def sender(provider, body, count=False):
            if count:
                return {"input_tokens":1200}
            attempts.append(body)
            if len(attempts) == 1:
                raise TimeoutError("mocked")
            keys = body["output_config"]["format"]["schema"]["required"]
            reply = (dict(state="identified", citations=["r"], evidence="insufficient",
                          action="clarify", explanation="Mock.") if "state" in keys
                     else {k:dict(relation="unknown",explanation="Mock.") for k in keys})
            if len(attempts) == 2:
                reply = {}
            return dict(model=body["model"], usage={"input_tokens":1200,"output_tokens":32},
                        stop_reason="end_turn",content=[{"type":"text","text":json.dumps(reply)}])
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            path, ledger = Path(tmp)/"calls", Path(tmp)/"claude_ledger"
            client = PilotClient(cfg,"claude",tasks,ledger,sender)
            collect(client,cfg,"claude",path,tasks)
            self.assertEqual(len(attempts),51)
            actual = score(path)
            self.assertTrue(actual["calls"]["ledger"]["requires_reconciliation"])
            self.assertEqual(actual["calls"]["ledger"]["missing_usage"],1)
            self.assertEqual(actual["calls"]["failed_tasks"], [tasks[0][0]])
            self.assertEqual(actual["calls"]["statuses"], {"valid":49,"invalid_schema":1,"failed":1})
            self.assertEqual(actual["candidate"]["B2"]["route"][1],20)
            with self.assertRaises(ValueError):
                collect(client,cfg,"claude",path,tasks)
            record = path/"PC02-B2.json"
            record.write_text(record.read_text().replace("Mock.","Modified."))
            with self.assertRaises(ValueError):
                score(path)

    def test_canary_and_resume_offline(self, _git):
        import contextlib
        import io
        from research.portable_pilot import main
        from research.compare_pilot_c import paired, masked_packet
        from research.score_pilot_c import score
        cfg, tasks = read(CONFIG), preflight()
        seen = []
        def sender(provider, body, count=False):
            if count:
                return {"input_tokens":300}
            seen.append(body)
            keys = body["output_config"]["format"]["schema"]["required"]
            reply = (dict(state="identified", citations=["r"], evidence="insufficient",
                          action="clarify", explanation="Mock.") if "state" in keys
                     else {k:dict(relation="unknown",explanation="Mock.") for k in keys})
            return dict(model=body["model"], usage={"input_tokens":300,"output_tokens":32},
                        stop_reason="end_turn",content=[{"type":"text","text":json.dumps(reply)}])
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            directory = Path(tmp)
            client = PilotClient(cfg,"claude",tasks,directory/"claude_ledger",sender)
            args = ["pilot","--provider","claude","--run","--approve-usd","5"]
            with patch("llm.pilot_transport.paid_client",return_value=client), patch(
                    "research.portable_pilot.OUTPUT",directory):
                with patch("sys.argv",args+["--canary"]):
                    main()
                self.assertEqual(len(seen),1)
                self.assertFalse((directory/"claude"/"complete.json").exists())
                with patch("sys.argv",args):
                    main()
            self.assertEqual(len(seen),50)
            metrics = score(directory/"claude")
            self.assertFalse(metrics["calls"]["ledger"]["requires_reconciliation"])
            self.assertEqual(paired(metrics,metrics)["changes"]["B3_route"]["change_pp"],0)
            packet, linkage = masked_packet([directory/"claude"],42)
            self.assertEqual(len(packet),50)
            self.assertEqual(set(packet),set(linkage))
            for key in ("provider","task","reference","report_index","exam_ids"):
                self.assertNotIn('"'+key+'":',json.dumps(packet))


class AblationTests(unittest.TestCase):
    def test_route_ablation_preserves_independent_prohibitions(self):
        from research.governance_c import ARM_NAMES
        r = scenario("control","scope",standard(),"closed","reject",requested_operation="commit_closure")
        for arm in ARM_NAMES:
            self.assertEqual(decide(r["case"],r["proposal"],arm=arm)["action"],"reject")
        del r["proposal"]["requested_operation"]
        self.assertEqual(decide(r["case"],r["proposal"],arm="without_state")["action"],"human_review")

    def test_recording_ablation_permits_late_import_only(self):
        from research.temporal_study import time_at
        events = standard()[:6]
        events[-1]["recorded_at"] = time_at(10)
        for cutoff, expected in ((4,"reject"),(7,"accept")):
            r = scenario("dev-time","time",events,"performed","reject",cutoff=cutoff)
            self.assertEqual(decide(r["case"],r["proposal"])["action"],"reject")
            self.assertEqual(decide(r["case"],r["proposal"],arm="without_recording_cutoff")["action"],expected)

    def test_unchecked_text_is_never_labeled_supported(self):
        r = scenario("dev-text","unknown",standard(),"closed","human_review",claim="Arbitrary claim")
        answer = verify_patient(r["case"],[r["proposal"]],ROSTER)["results"][0]
        self.assertEqual((answer["action"],answer["evidence"]),("human_review","unscored"))

    def test_full_development_replay(self):
        from research.temporal_study import development
        for row in development():
            with self.subTest(template=row["template"]):
                self.assertEqual(decide(row["case"],row["proposal"])["action"], row["expected"])


class VersionChecks(unittest.TestCase):
    def test_version_and_partition_snapshots(self):
        from research.pilot_integrity import verify_analysis
        self.assertGreater(len(verify_analysis()["files"]), 5)
        self.assertEqual(partitions(),read(Path("evaluation/pilot_c/partitions.json")))

    def test_local_ledger_and_review_reproduce(self):
        from research.score_pilot_c import score
        from research.pilot_explanations import audit
        root = Path("results/radiology/pilot_c")
        self.assertEqual(score(root/"local"),read(root/"local_metrics.json"))
        self.assertEqual(audit(root/"local",Path("evaluation/pilot_c/local_explanation_review.json")),
                         read(root/"local_explanations.json"))
