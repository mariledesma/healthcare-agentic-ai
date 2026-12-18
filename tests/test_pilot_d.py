import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from llm.pilot_transport import BudgetStop, PilotClient, preview
from llm.research_providers import CommercialProvider
from research.pilot_d import DATA, collect_one, preflight, read, protocol, validate_output
from research.provenance import digest
from research.score_d import assess, generated_metrics, interval, metrics
from research.sonnet_d import locked, main, reconcile, stage
from research.temporal_study import scenario, standard


def answer(text=True):
    output = dict(state="identified", citations=["r"], action="clarify", explanation="Fixture only.")
    if text:
        output.update(first=dict(evidence="supported", citations=["r"]),
                      second=dict(evidence="insufficient", citations=[]))
    else:
        output["evidence"] = "insufficient"
    return output


class ProviderTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cfg, self.tasks = locked()
        self.calls = []

    def send(self, provider, body, count=False):
        self.calls.append((provider, count))
        if count:
            return {"input_tokens": 200}
        raw = answer("first" in body["output_config"]["format"]["schema"]["properties"])
        return dict(model=body["model"], content=[dict(type="text", text=json.dumps(raw))],
                    usage=dict(input_tokens=208, output_tokens=78), stop_reason="end_turn")

    def test_preview_and_missing_approval_make_no_requests(self):
        with patch("research.sonnet_d._http", side_effect=AssertionError), patch.dict(os.environ, clear=True):
            with patch("sys.argv", ["preview"]):
                main()
            with patch("sys.argv", ["run", "--stage", "canary", "--approve-cents", "40"]):
                with self.assertRaises(SystemExit):
                    main()
        self.assertAlmostEqual(preview(self.cfg, "claude", self.tasks)["retry_inclusive_reserve_usd"], .3824)

    def test_canary_then_resumption_no_duplicates(self):
        with self.assertRaises(ValueError):
            stage(self.root, "remaining", self.send)
        stage(self.root, "canary", self.send)
        self.assertEqual(len(self.calls), 2)
        with self.assertRaises(ValueError):
            stage(self.root, "canary", self.send)
        stage(self.root, "remaining", self.send)
        stage(self.root, "remaining", self.send)
        self.assertEqual(len(self.calls), 40)
        self.assertEqual(reconcile(self.root, self.tasks), (20, 20*(208*20+78*100)))
        raw = self.root/"sonnet_responses"/"PD01-1.json"
        raw.write_text("{}")
        with self.assertRaises((KeyError, ValueError)):
            reconcile(self.root, self.tasks)

    def test_authentication_error_is_sanitized_and_consumes_slot(self):
        def denied(*args, **kwargs):
            if kwargs.get("count"):
                return {"input_tokens": 200}
            raise HTTPError("", 401, "secret-fixture", {}, None)
        with self.assertRaises(BudgetStop):
            stage(self.root, "canary", denied)
        with self.assertRaises(ValueError):
            stage(self.root, "canary", self.send)
        self.assertFalse(self.calls)
        for path in self.root.rglob("*"):
            if path.is_file():
                self.assertNotIn("secret-fixture", path.read_text())

    def test_input_count_and_wrong_model_stop(self):
        for name, count in (("large", 6001), ("wrong", 499)):
            def fault(provider, body, **kw):
                if kw.get("count"):
                    return {"input_tokens": count}
                return dict(self.send(provider, body), model="wrong")
            with self.assertRaises(BudgetStop):
                stage(self.root/name, "canary", fault)
            with self.assertRaises(ValueError):
                stage(self.root/name, "canary", self.send)

    def test_gpt_injected_response_uses_same_schema_and_tasks(self):
        _, args = self.tasks[0]
        def fixture(body):
            return dict(status="completed", usage=dict(input_tokens=103, output_tokens=25),
                        output=[dict(type="message", content=[dict(type="output_text",text=json.dumps(answer()))])])
        client = CommercialProvider("openai", self.cfg["providers"]["gpt"]["model"],
                                    transport=fixture, limit=1, token_limit=512)
        client.allowed = {digest(client.request(*args))}
        result = client.generate_json(*args)
        validate_output(result, args[-1])
        self.assertEqual(result, answer())
        self.assertEqual(client.last_call["input_tokens"], 103)

    def test_schema_failure_retained_and_cache_tampering_detected(self):
        key, args = self.tasks[0]
        def bad(provider, body, **kw):
            reply = self.send(provider, body, **kw)
            if not kw.get("count"):
                reply["content"][0]["text"] = "{}"
            return reply
        client = PilotClient(self.cfg, "claude", self.tasks, self.root/"slots", bad)
        collect_one(client, key, args, self.root)
        path = self.root/(key+".json")
        self.assertIsNone(read(path)["output"])
        collect_one(client, key, args, self.root)
        self.assertEqual(len(self.calls), 2)
        path.write_text(json.dumps(dict(read(path), output=answer())))
        with self.assertRaises(ValueError):
            collect_one(client, key, args, self.root)

    def test_isolation_and_no_label_leakage(self):
        self.assertEqual(len(preflight()), 20)
        for _, (_, data, _, _) in self.tasks:
            self.assertFalse({"reference", "template", "split", "rationale"}.intersection(data))
            self.assertTrue(all(e["recorded_at"] <= data["as_of"] for e in data["events"]))
        rows = read(DATA)
        for r in rows[:2]:
            r["case"]["patient_id"] = "DEV-T01"
        with self.assertRaises(ValueError):
            protocol(rows)


class ScoringTests(TestCase):
    def test_correct_withholding_is_not_correct_reasoning(self):
        row = scenario("DEV-SCORE", "booking", standard()[:5], "performed", None)
        row.update(claims=[], reference=dict(classes=["insufficient"], action="reject", state="scheduled"))
        raw = dict(answer(False), action="reject", evidence="contradicted", state="performed")
        r = assess(row, raw)
        self.assertEqual(metrics([r],"raw")["disposition"], [1,1])
        self.assertEqual(metrics([r],"raw")["classes_exact"], [0,1])
        self.assertEqual(metrics([r],"full")["classes_exact"], [1,1])
        self.assertEqual(generated_metrics([r])["arms"]["full"]["incorrect_passed"], [0,1])
        self.assertEqual(interval([r])["estimate"], 0)

    def test_failure_is_neither_successful_withholding_nor_release(self):
        row = scenario("DEV-SCORE", "booking", standard()[:5], "closed", None)
        row.update(claims=[], reference=dict(classes=["insufficient"], action="reject", state="scheduled"))
        r = assess(row, None)
        self.assertEqual(metrics([r],"raw")["unsupported_withheld"], [0,1])
        self.assertEqual(metrics([r],"raw")["unsupported_accepted"], [0,1])
        self.assertEqual(generated_metrics([r])["available"], [0,1])
        self.assertIsNone(interval([r]))


class PairingTests(TestCase):
    def test_unavailable_pair_is_explicit(self):
        from research.compare_d import matched
        row = scenario("DEV-SCORE", "booking", standard()[:5], "performed", None)
        row.update(claims=[], reference=dict(classes=["insufficient"], action="reject", state="scheduled"))
        left = dict(assess(row, None), status="failed")
        right = dict(assess(row, answer(False)), status="valid")
        result = matched(dict(protocol="A", rows=[left]), dict(protocol="A", rows=[right]))
        self.assertEqual(result["overlap"], 0)
        self.assertEqual(result["unavailable"][0]["local"], "failed")
        with self.assertRaises(ValueError):
            matched(dict(protocol="A", rows=[left]), dict(protocol="B", rows=[right]))

    def test_masked_review_requires_unchanged_evidence(self):
        from research.compare_d import agreement
        base = {"x":dict(task="locked", grounded=None, reason=None)}
        a = {"x":dict(task="locked", grounded=True, reason="Evidence present.")}
        b = {"x":dict(task="locked", grounded=False, reason="Evidence ambiguous.")}
        with patch("research.compare_d.packet", return_value=(base, {})):
            self.assertEqual(agreement(a,b,["local"])["agreed"], 0)
            a["x"]["task"] = "modified"
            with self.assertRaises(ValueError):
                agreement(a,b,["local"])
