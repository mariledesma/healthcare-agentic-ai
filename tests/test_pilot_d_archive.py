"""Regression replay only. No model access or reserve inference."""
from unittest import TestCase
from unittest.mock import patch
from research.compare_d import packet
from research.pilot_d import DATA, ROOT, read
from research.score_d import assess, score, verify_lock


class PreservedFollowup(TestCase):
    def test_local_archive_and_masking_reconstruct_offline(self):
        verify_lock()
        with patch("llm.llm_client.LLMClient.generate_json", side_effect=AssertionError), \
                patch("llm.research_providers.CommercialProvider.generate_json", side_effect=AssertionError):
            actual = score("local", read(ROOT/"local_audit.json"))
            self.assertEqual(actual, read(ROOT/"local_metrics.json"))
            review, key = packet(["local"])
            self.assertEqual(review, read(ROOT/"local_review/review.json"))
            self.assertEqual(key, read(ROOT/"local_review/coordinator_only.json"))
            self.assertEqual(len(key), actual["generated"]["available"][0])
            for item in review.values():
                self.assertFalse({"patient_id","reference","provider","case_id"} & item["task"].keys())
                self.assertFalse(any("patient_id" in e for e in item["task"]["events"]))

    def test_decisions_do_not_depend_on_reference_or_raw_route(self):
        for row in read(DATA):
            result = read(ROOT/"local"/(row["case"]["case_id"]+".json"))["output"]
            alternate = dict(result, action="human_review") if result else None
            expected = assess(row, result)
            altered = assess(dict(row,reference={}), alternate)
            self.assertEqual(expected["generated"], altered["generated"])
            for name in ("action", "classes", "gate", "checks"):
                self.assertEqual(expected["arms"]["full"][name], altered["arms"]["full"][name])
