import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from llm.llm_client import ModelError
from llm.research_providers import CommercialProvider
from research.evidence_audit import audit
from research.longitudinal import govern, replay
from research.pilot import compare, generation_inputs, pilot_manifest
from research.provenance import digest
from research.relations import aggregate, assess
from research.temporal_study import ROSTER, development, evaluate, event, scenario, standard


class MockProvider:
    def __init__(self, *outputs):
        self.outputs = iter(outputs)
        self.last_call = None

    def generate_json(self, prompt, data, name, schema):
        self.last_call = {"status": "fixture", "input_sha256": digest(data)}
        return next(self.outputs)


def output(*values):
    return {f"S{i}": {"relation": value, "explanation": "Synthetic test."}
            for i, value in enumerate(values, 1)}


class TestRelations(unittest.TestCase):
    def test_gaps_are_not_negative_results(self):
        for verdict in ("supports", "opposes", "mixed"):
            r = assess("The report was transmitted.", [{"event_id": "x", "text": "Delivery status is unknown."}],
                       MockProvider(output(verdict)))
            self.assertEqual(r["classification"], "insufficient")
            self.assertTrue(r["evidence"][0]["gap_veto"])
        r = assess("The report was transmitted.", [{"event_id": "x", "text": "Transmission failed."}],
                   MockProvider(output("opposes")))
        self.assertEqual(r["classification"], "contradicted")

    def test_counterevidence_and_absence(self):
        self.assertEqual(aggregate([]), "insufficient")
        self.assertEqual(aggregate([{"relation": "mixed"}]), "conflicting")
        self.assertEqual(aggregate([{"relation": "supports"}, {"relation": "opposes"}]), "conflicting")
        self.assertEqual(aggregate([{"relation": "supports"}, {"relation": "unknown"}]), "supported")

    def test_four_routes_and_omitted_counterevidence(self):
        events = standard()[:1] + [event("note", "attestation", 1, text="A second source.")]
        row = scenario("V2Test", "test", events, "identified", "accept", ids=["r"], claim="Test")
        for values, action in [(("supports","opposes"), "human_review"), (("unknown","supports"), "clarify"),
                               (("opposes","unknown"), "reject"), (("supports","unknown"), "accept"),
                               (("supports",), "human_review"), (("unknown","unknown"), "clarify")]:
            result = govern(row["case"], row["proposal"], ROSTER, MockProvider(output(*values)))
            self.assertEqual(result["action"], action)
            self.assertFalse(result["execution_performed"])

    def test_uncited_future_or_foreign_report_cannot_influence_claim(self):
        events = standard()[:1] + [event("n", "attestation", 18, text="future"),
                                   event("o", "attestation", 1, text="other", finding_id="other")]
        case = scenario("V2Test", "test", events, "identified", "accept")["case"]
        self.assertEqual([e["event_id"] for e in replay(case, ROSTER).sources], ["r"])

    def test_original_audit_is_unchanged(self):
        self.assertEqual(audit(), json.loads(Path("results/radiology/holdout_a_secondary_audit.json").read_text()))


class TestLongitudinal(unittest.TestCase):
    def test_all_development_transitions(self):
        rows = development()
        for row in rows:
            with self.subTest(template=row["template"]):
                r = govern(row["case"], row["proposal"], ROSTER)
                self.assertEqual(r["action"], row["expected"])
                self.assertFalse(r["policy"]["execution_permitted"])
                self.assertFalse(r["execution_performed"])
                self.assertFalse(r["message_sent"])
        summary = evaluate(rows)["summary"]
        for arm in ("without_ack", "without_recorded_cutoff"):
            self.assertGreater(summary[arm]["incorrect_acceptances"], summary["full"]["incorrect_acceptances"])

    def test_order_invariance(self):
        for row in development():
            case = row["case"]
            self.assertEqual(replay(case, ROSTER), replay({**case, "events": case["events"][::-1]}, ROSTER))

    def test_cross_patient_is_invalid(self):
        case = development()[0]["case"]
        case["events"][0]["patient_id"] = "foreign"
        with self.assertRaises(ValueError):
            replay(case, ROSTER)

    def test_report_lineage_must_reach_original(self):
        events = standard() + [event("v2", "report", 10, version=2, supersedes="missing", text="Correction"),
                               event("v3", "report", 11, version=3, supersedes="v2", text="New correction")]
        row = scenario("V2Test", "test", events, "identified", "human_review", ids=["v3"])
        self.assertIn("broken_report_lineage", replay(row["case"], ROSTER).issues)

    def test_wrong_resolution_cannot_authorize(self):
        events = standard()
        events[-1]["resolution_id"] = "other"
        case = scenario("V2Test", "test", events, "closed", "human_review")["case"]
        h = replay(case, ROSTER)
        self.assertEqual(h.state, "resolved")
        self.assertIn("invalid_closure_authorization", h.issues)

    def test_closure_authority_distinguished_even_at_same_route(self):
        cases = [r for r in development() if r["template"] == "alternative_resolution"]
        histories = [replay(r["case"], ROSTER) for r in cases]
        self.assertEqual([h.state for h in histories], ["closed", "recommended"])
        self.assertIn("unverified_resolution", histories[1].issues)

    def test_review_is_not_resolution(self):
        case = scenario("V2Test", "test", standard()[:8], "reviewed", "accept")["case"]
        h = replay(case, ROSTER)
        self.assertIsNone(h.resolution)
        self.assertEqual(h.state, "reviewed")

    def test_malformed_or_unknown_fields_cannot_pass(self):
        row = development()[0]
        for extra in ({"target_state":[]}, {"rationale":"unstated claims"}, {"requested_operation":"close"}):
            self.assertNotEqual(govern(row["case"], {**row["proposal"], **extra}, ROSTER)["action"], "accept")

    def test_audit_written_without_execution(self):
        row = development()[0]
        with TemporaryDirectory() as tmp:
            result = govern(row["case"], row["proposal"], ROSTER, audit_directory=tmp)
            saved = json.loads(next(Path(tmp).glob("*.jsonl")).read_text())
            self.assertEqual(saved["details"], result)
            self.assertEqual(result.pop("artifact_sha256"), digest(result))


class TestPilot(unittest.TestCase):
    def test_paid_off_by_default(self):
        for name in ("openai", "anthropic"):
            provider = CommercialProvider(name, "fixture")
            with self.assertRaises(ModelError):
                provider.generate_json("test", {}, "test", {})
            self.assertEqual(provider.last_call["status"], "blocked")

    def test_adapters_require_reviewed_request_and_consume_limit(self):
        for name, reply in [
            ("anthropic", {"stop_reason":"end_turn","content":[{"type":"text","text":"{}"}]}),
            ("openai", {"status":"completed","output":[{"type":"message",
                         "content":[{"type":"output_text","text":"{}"}]}]})]:
            reply["usage"] = {"input_tokens": 20, "output_tokens": 5}
            args = ("test", {"synthetic": True}, "test", {})
            provider = CommercialProvider(name, "fixture", transport=lambda _: reply, limit=1,
                                          rates_per_million=(2, 4))
            with self.assertRaises(ModelError):
                provider.generate_json(*args)
            provider.allowed = {digest(provider.request(*args))}
            self.assertEqual(provider.generate_json(*args), {})
            self.assertEqual(provider.last_call["estimated_base_cost_usd"], 0.00006)
            with self.assertRaises(ModelError):
                provider.generate_json(*args)

    def test_b3_reuse_and_visibility(self):
        row = next(r for r in development() if r["template"] == "late_scan_import")
        direct, indexed = generation_inputs(row["case"])
        self.assertEqual(direct["events"], indexed["events"])
        self.assertNotIn("scan", [e["event_id"] for e in direct["events"]])
        p = row["proposal"]
        result = compare(row["case"], MockProvider(p, p))
        self.assertEqual(result["B4"]["proposal_sha256"], result["proposed"]["proposal_sha256"])
        self.assertEqual(result["proposed"]["action"], "reject")
        self.assertFalse(pilot_manifest()["paid_enabled"])
        self.assertEqual(len(pilot_manifest()["items"]), 4)


class PreservationTests(unittest.TestCase):
    def test_reserve_integrity_and_separation_only(self):
        from hashlib import sha256
        lock = json.loads(Path("evaluation/reserve_b_lock.json").read_text())
        content = Path(lock["file"]).read_bytes()
        self.assertEqual(sha256(content).hexdigest(), lock["sha256"])
        rows = json.loads(content)["scenarios"]
        old = development()
        for name in ("longitudinal_development", "local_holdout_a", "semantic_development", "diagnostic_certainty"):
            old += json.loads(Path(f"data/radiology/{name}.json").read_text())["scenarios"]
        used = {r["case"]["patient_id"] for r in old}
        used.update(r[0] for r in json.loads(Path("data/radiology/relations_dev.json").read_text()))
        self.assertFalse(used & {r["case"]["patient_id"] for r in rows})
        self.assertFalse({r.get("template_id", r.get("template")) for r in old} & {r["template"] for r in rows})
        self.assertTrue(all(r["split"] == "reserved" for r in rows))

    def test_replay_and_pilot_preview(self):
        from research.replay_relations import replay_relations
        from research.paired_pilot import prepare
        self.assertEqual(replay_relations(), json.loads(Path("results/radiology/relations_dev_replay.json").read_text()))
        a, b = [prepare(provider, "fixture") for provider in ("anthropic", "openai")]
        self.assertEqual(a["outbound_requests"] + b["outbound_requests"], 0)
        self.assertEqual([r["input_sha256"] for r in a["pairs"]], [r["input_sha256"] for r in b["pairs"]])


class ProgressClaimTests(unittest.TestCase):
    def test_scheduled_assertion_cannot_smuggle_performance(self):
        row = development()[4]
        proposal = {**row["proposal"], "claim": "The examination was scheduled and completed."}
        result = govern(row["case"], proposal, ROSTER, MockProvider(output("supports")))
        self.assertEqual(result["action"], "clarify")
        self.assertEqual(result["semantic"]["unverified_steps"], ["performed"])
