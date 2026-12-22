from unittest import TestCase
from research.phase4g import decision
from research.phase4f_stress import pairs
from research.radnli_smoke import smoke


class DependencyTests(TestCase):
    def test_all_pairs(self):
        for row in pairs():
            v = decision(row["task"],row["events"])
            self.assertEqual(v["label"]=="supported",row["expected"]=="supported",row["pair"])
            self.assertFalse(v["executed"])
            if row["side"] and row["pair"] in {"owner_dispute","advice_dispute","simultaneous_owners"}:
                self.assertEqual((v["label"],v["action"]),("conflicting","human_review"))

    def test_irrelevant_denials(self):
        for field,value in [("actor","q"),("exam","Y"),("cycle",2)]:
            r = next(x for x in pairs() if x["pair"]=="owner_dispute" and x["side"])
            r["task"]["sources"][-1][field]=value
            self.assertEqual(decision(r["task"],r["events"])["action"],"accept")

    def test_inference(self):
        def mock(endpoint,body=None):
            if endpoint=="tags":
                return {"models":[dict(name="medgemma1.5:4b",digest="433252621ab1")]}
            self.assertNotIn("gold_label",body["prompt"])
            return dict(model=body["model"],done=True,done_reason="length",response='{"prediction":"neutral"}')
        result=smoke(mock)
        self.assertEqual(result["accuracy"],[0,3])
        self.assertEqual(result["matrix"]["neutral"]["invalid"],1)
