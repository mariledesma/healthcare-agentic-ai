import unittest
from research.natural import episode, histories, ORDER, ARMS
from research.natural_analysis import assess, score


class TestNatural(unittest.TestCase):
    def trial(self, selected):
        task = next(histories())
        calls = {}

        def ask(step, prompt, data, schema):
            calls[step] = (data, schema)
            if step == "select":
                return dict(sections=selected)
            if step.endswith("audit"):
                result = dict(gap="acquisition")
                if "sections" in schema["properties"]:
                    result["sections"] = ["outside_records","outside_records","coordination","orders"]
                return result
            return dict(action="accept", label="supported", citations=["D01","D03","D14"], explanation="fixture")

        row = episode(task, ask)
        self.assertEqual(len(calls), 8)
        self.assertNotIn("records", calls["select"][0])
        for arm in ARMS:
            self.assertEqual(calls[arm+"-revise"][0]["original"], row["initial"])
            self.assertEqual(calls[arm+"-revise"][1], calls["initial"][1])
        self.assertEqual(calls["ordinary-audit"][0]["records"], task["sources"])
        self.assertEqual(calls["fixed-audit"][0], calls["adaptive-audit"][0])
        return row, assess(1, task, row)

    def test_voluntary_all(self):
        row, metrics = self.trial(ORDER)
        for arm in ARMS:
            self.assertEqual(row[arm]["added"], [])
            self.assertEqual(metrics[arm]["documents"], 16)
            self.assertEqual(score([metrics], arm)["recovered"], [0,0])

    def test_hidden_citation_does_not_release(self):
        row, metrics = self.trial(["radiology"])
        self.assertEqual(row["checked"], "clarify")
        self.assertEqual(row["fixed"]["added"], ["imaging_log","coordination"])
        self.assertEqual(row["adaptive"]["added"], ["outside_records","coordination"])
        self.assertEqual(score([metrics],"fixed")["recovered"], [1,1])
        self.assertEqual(score([metrics],"adaptive")["recovered"], [0,1])
        self.assertEqual(row["adaptive"]["checked"], "clarify")
        self.assertEqual(row["ordinary"]["checked"], "accept")

    def test_roster(self):
        charts = list(histories())
        self.assertEqual(len({t["patient"] for t in charts}), 6)
        for task in charts:
            self.assertEqual(len(task["sources"]), 16)
            self.assertEqual({s["section"] for s in task["sources"]}, set(ORDER))
            self.assertTrue(all(s["recorded"] <= task["cutoff"] for s in task["sources"]))

    def test_failure_is_not_a_negative_decision(self):
        task = next(histories())
        metrics = assess(1, task, {"error":"truncated"})
        self.assertIsNone(metrics["initial"]["checked"])
        for arm in ARMS:
            s = score([metrics], arm)
            self.assertEqual(s["failed"], [1,1])
            self.assertEqual(s["restored"], [0,0])
            self.assertEqual(s["recovered"], [0,0])

    def test_archived_arms_and_equal_budgets(self):
        import json
        from research.natural_run import ROOT, collect
        for provider in ("sonnet","local","compact"):
            folder = ROOT / provider
            self.assertEqual(len(list(collect(provider))), 6)
            for path in folder.glob("*.input.json"):
                body = json.loads(path.read_text())
                self.assertEqual(body.get("max_tokens", body.get("options",{}).get("num_predict")), 512)
