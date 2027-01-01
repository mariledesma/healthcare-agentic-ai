import json
from unittest import TestCase, mock
from tempfile import TemporaryDirectory
from pathlib import Path
from research.language import charts
from research.solo_run import trial, masked, collect, parse
from research.short_agent import ANSWER


class Readiness(TestCase):
    def test_locked_before_network(self):
        with TemporaryDirectory() as folder, mock.patch("research.solo_run.LOCK",Path(folder)/"absent"), mock.patch("research.solo_run.auth") as auth:
            with self.assertRaises(RuntimeError):
                list(collect(True))
            auth.assert_not_called()

    def test_only_eligible_opaque_ids(self):
        t=next(charts())[1]
        t["sources"][2]["link"]="r"
        t["sources"][-1]["recorded"]="2028-02-01T00:00:00Z"
        view,mapping=masked(t)
        self.assertNotIn("x",mapping)
        self.assertEqual(view["sources"][2]["link"],mapping["r"])
        self.assertTrue(all(s["id"].startswith("doc-") for s in view["sources"]))

    def test_malformed(self):
        with self.assertRaises(ValueError):
            parse(dict(stop_reason="end_turn",content=[dict(text="{}")]),ANSWER)
        with self.assertRaises(ValueError):
            parse(dict(stop_reason="max_tokens"),ANSWER)

    def test_mock_transport_and_parity(self):
        t=next(charts())[1]
        log={}
        def send(stage,params):
            self.assertEqual(params["model"],"claude-sonnet-5-5")
            self.assertEqual(params["max_tokens"],512)
            data=json.loads(params["messages"][0]["content"])
            log[stage]=data
            if stage=="read0":
                result=dict(read=[x["id"] for x in data["directory"]],gap="investigate")
            elif stage=="plain":
                return dict(stop_reason="max_tokens")
            else:
                result=dict(action="accept",label="supported",citations=[s["id"] for s in log["proposal"]["sources"]],explanation="fixture")
            return dict(stop_reason="end_turn",content=[dict(text=json.dumps(result))])
        row=trial(t,send)
        self.assertEqual(log["plain"],log["rubric"])
        self.assertIsNone(row["comparisons"]["plain"])
        self.assertTrue(row["comparisons"]["rubric"])
        self.assertTrue(row["advisory_release"])
        self.assertFalse(row["executed"])

    def test_wording_replay(self):
        from research.wording_score import score, ROOT, read
        self.assertEqual(score(),read(ROOT/"analysis.json"))

    def test_document_inventory(self):
        from research.solo_reference import checked
        keys=set()
        for state in checked():
            view,codes=masked(state["task"])
            self.assertTrue(set(codes.values()).isdisjoint(keys))
            keys.update(codes.values())
            self.assertEqual(len(view["sources"]),len(codes))
            self.assertNotIn("route",view)
            self.assertNotIn("author",view)

    def test_candidate_matches_release(self):
        from research.solo_run import candidate, read
        self.assertEqual(candidate(),read(Path("evaluation/solo/primary_candidate.json")))

    def test_failure_in_standalone_denominator(self):
        from research.solo_results import report
        with mock.patch("research.solo_results.analyze",return_value={}):
            out=report({"fixture":dict(route="accept",support="supported")},
                       {"fixture":dict(raw=None,tracker="accept")})
            self.assertEqual(out["tracker"]["retained"],[1,1])
            self.assertEqual(out["raw"]["retained"],[0,1])
            self.assertEqual(out["raw"]["unsupported"],[0,0])
