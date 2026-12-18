"""Offline regression checks for cross-model comparisons and the spending record."""
from unittest import TestCase
from research.pilot_d_audit import audit, compare, difference
from research.pilot_d import ROOT, read


class PairedAnalysis(TestCase):
    def test_identical_archive_has_zero_model_differences(self):
        local = read(ROOT/"local_metrics.json")
        result = compare(local,local)
        self.assertEqual(result["overlap"],15)
        for d in result["claude_minus_local"].values():
            self.assertEqual(d["estimate"],0)
            self.assertEqual(d["patients"],9)
            self.assertEqual(d["percentile95"],[0,0])

    def test_effect_sign_and_clustering(self):
        rows = [(dict(patient="A",value=-1),dict(patient="A",value=1)),
                (dict(patient="A",value=0),dict(patient="A",value=0)),
                (dict(patient="B",value=0),dict(patient="B",value=1))]
        effect = difference(rows,lambda r:r["value"])
        self.assertEqual(effect["n"],3)
        self.assertEqual(effect["patients"],2)
        self.assertEqual(effect["estimate"],1)
        self.assertEqual(effect["percentile95"],[1,1])
        self.assertIsNone(difference([],lambda r:False))

    def test_archives_and_charges_reconstruct_without_inference(self):
        from unittest.mock import patch
        from research.compare_d import packet
        from research.pilot_d import load_record, preflight
        from research.score_d import assess
        with patch("llm.llm_client.LLMClient.generate_json", side_effect=AssertionError), \
                patch("llm.research_providers.CommercialProvider.generate_json", side_effect=AssertionError):
            evidence = audit()
            self.assertEqual(evidence, read(ROOT/"comparison/accounting_and_effects.json"))
            costs = evidence["accounting"]
            self.assertEqual(costs["stop_reasons"], {"end_turn": 20})
            self.assertEqual(costs["pending"], 0)
            self.assertLessEqual(costs["usd"], .40)
            self.assertEqual(sum(r["input_tokens"]*2 + r["output_tokens"]*10
                                 for r in costs["receipts"]), round(costs["usd"]*1_000_000))
            masked, key = packet(["local","claude"])
            self.assertEqual(masked, read(ROOT/"comparison/review.json"))
            self.assertEqual(key, read(ROOT/"comparison/coordinator_only.json"))
            self.assertEqual(len(key), 35)
            first,args = preflight()[0]
            record = load_record(ROOT/"claude"/(first+".json"),first,args)
            from research.pilot_d import DATA
            self.assertEqual(assess(read(DATA)[0], record["output"]), read(ROOT/"canary_check.json")["assessment"])
