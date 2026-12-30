import unittest
from research.missed import pairs, experiment, INITIAL, SECOND
from research.gap_recovery import recover, GOAL, REVISE
from research.short_parity import eligible


def abstain():
    return dict(action="clarify", citations=[], label="insufficient", explanation="Gap")


class TestOmission(unittest.TestCase):
    def test_shared_initial_and_reconsideration(self):
        calls = {}
        saved = {}

        def ask(step, prompt, data, schema):
            self.assertNotIn(step, calls)
            calls[step] = (prompt, data)
            if prompt == GOAL:
                return dict(tool="exam", gap="occurrence")
            return abstain()

        experiment(ask, saved.__setitem__)
        self.assertEqual(len(saved), 8)
        self.assertEqual(len(calls), 32)
        for initial, variants in pairs():
            key = initial["patient"]
            self.assertEqual(calls[key+"-initial"], (INITIAL, initial))
            self.assertEqual(calls[key+"-same"], (SECOND, dict(case=initial, proposal=abstain())))
            self.assertEqual(variants[0][1], "accept")
            self.assertNotEqual(variants[1][1], "accept")
            for i, (extra, _) in enumerate(variants):
                name = f"{key}-{i}"
                self.assertNotIn(extra["id"], {s["id"] for s in initial["sources"]})
                task = dict(initial, sources=initial["sources"]+[extra])
                self.assertEqual(calls[name+"-full"], (SECOND, dict(case=eligible(task), proposal=abstain())))
                trace = saved[name]["recovery"]["trace"]
                self.assertLessEqual(len(trace), 4)
                self.assertIn(extra, [s for t in trace for s in t["records"]])
                self.assertEqual(calls[name+"-revision"][1]["reads"], trace)

    def test_unavailable_scan_never_seen_or_accepted(self):
        initial, variants = next(pairs())
        future = dict(variants[0][0], id="hidden_scan", recorded="2029-01-01T00:00:00Z")
        task = dict(initial, sources=initial["sources"]+[future])

        def ask(step, prompt, data, schema):
            self.assertNotIn("hidden_scan", str(data))
            if prompt == GOAL:
                return dict(tool="exam", gap="occurrence")
            self.assertEqual(prompt, REVISE)
            return dict(abstain(), action="accept", label="supported", citations=["r","a","s"])

        self.assertNotEqual(recover(task, abstain(), ask)["action"], "accept")

    def test_symmetry_and_blocked_denominators(self):
        from research.missed_analysis import symmetric, score
        case, variants = list(pairs())[3]
        task = dict(case, sources=case["sources"]+[variants[1][0]])
        self.assertEqual(symmetric(task, dict(abstain(), action="reject"), task["sources"]), "human_review")
        rows = [dict(route="accept", raw_gate="reject", result="accept"),
                dict(route="accept", raw_gate="accept", result="accept"),
                dict(route="reject", raw_gate="reject", result=None)]
        scores = score(rows, "result")
        self.assertEqual(scores["restored"], [1, 1])
        self.assertEqual(scores["wrongly_restored"], [0, 1])
        self.assertEqual(scores["failed"], 1)

    def test_replay_and_paired_roster(self):
        from research.missed_analysis import ROOT, replay, observations
        for provider in ("sonnet", "local"):
            folder = ROOT / provider
            replay(folder)
            rows = list(observations(folder))
            self.assertEqual(len(rows), 8)
            self.assertEqual(len({r["patient"] for r in rows}), 4)
            self.assertEqual(sum(r["route"] == "accept" for r in rows), 4)
            for a, b in zip(rows[::2], rows[1::2]):
                self.assertEqual((a["patient"], a["raw"], a["same"]),
                                 (b["patient"], b["raw"], b["same"]))
