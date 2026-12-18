"""Reproduce the approved pilot from receipts only. No network, credentials or inference."""
import unittest
from pathlib import Path

from llm.sonnet_budget import ROOT, load, summary
from research.pilot_design import read
from research.pilot_c_sensitivity import report
from research.pilot_explanations import audit
from research.score_pilot_c import score
from research.sonnet_audit import accounting, paired_states
from research.compare_pilot_c import paired
from research.provenance import digest


class SonnetReplay(unittest.TestCase):
    def test_preserved_criteria(self):
        old = read(Path("evaluation/pilot_c/analysis_lock_medgemma.json"))["files"]
        new = read(Path("evaluation/pilot_c/analysis_lock.json"))["files"]
        self.assertEqual([f for f,v in old.items() if new[f] != v],["llm/pilot_transport.py"])

    def test_receipts_and_spending(self):
        self.assertEqual(accounting(ROOT),read(ROOT/"sonnet_audit.json")["accounting"])
        with (ROOT/"sonnet_spend.jsonl").open() as stream:
            events=load(stream)
        replies=[r for r in events if r["kind"]=="reply"]
        self.assertEqual(len({r["request"] for r in replies}),50)
        self.assertEqual(len(replies),50)
        self.assertTrue(all(r["attempt"]==1 for r in replies))
        self.assertEqual(summary()["accounted_usd"],0.190162)
        self.assertEqual(summary()["pending"],0)
        self.assertTrue(all(r["usage"]["output_tokens_details"]["thinking_tokens"]==0 for r in replies))
        self.assertEqual(len({read(p)["id"] for p in (ROOT/"sonnet_responses").glob("*.json")}),50)
        first=read(ROOT/"sonnet_five_checkpoint.json")
        self.assertEqual(first["verified"],14)
        self.assertEqual(first["budget"]["accounted_usd"],replies[13]["cumulative"]/10_000_000)

    def test_comparison_and_generated_pairs(self):
        a,b=score(ROOT/"local"),score(ROOT/"claude")
        self.assertEqual(a,read(ROOT/"local_metrics.json"))
        self.assertEqual(b,read(ROOT/"claude_metrics.json"))
        self.assertEqual(paired(a,b),read(ROOT/"comparison/paired.json"))
        self.assertEqual(paired_states(a,b)["results"],read(ROOT/"sonnet_audit.json")["results"])
        self.assertEqual(report(),read(ROOT/"citation_sensitivity.json"))
        for row in b["rows"]:
            self.assertEqual(row["generated"]["sha256"],digest(row["generated"]["proposal"]))
            self.assertEqual(row["generated"]["sha256"],row["generated"]["full"]["proposal_sha256"])

    def test_provisional_coding_is_complete(self):
        result=audit(ROOT/"claude",Path("evaluation/pilot_c/claude_explanation_review.json"))
        self.assertEqual(result,read(ROOT/"claude_explanations.json"))
