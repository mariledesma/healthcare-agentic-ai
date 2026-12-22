from unittest import TestCase
from research.short_agent import cases, episode, check, tracker
from research.short_review import ablate, kappa
from research.short_benchmark import draft


class ShortStudy(TestCase):
    def test_scope(self):
        rows=draft()
        self.assertEqual(len(rows),128)
        self.assertEqual(len({r["patient"] for r in rows}),32)
        for a,b,c,d in zip(*[iter(rows)]*4):
            self.assertEqual(a["sources"],c["sources"][::-1])
            self.assertEqual(b["sources"],d["sources"][::-1])
            self.assertEqual(a["sources"][:-1],b["sources"][:-1])

    def test_tools(self):
        task=next(cases())[1]
        def ask(name,prompt,data,schema):
            if name=="read0":
                return dict(tool="activity",gap="exam")
            if name=="read1":
                self.assertNotIn("activity",data["choices"])
                return dict(tool="finish",gap="booking only")
            if name=="agent":
                self.assertEqual(len(data["sources"]),1)
            return dict(action="accept",citations=["t"])
        r=episode(task,ask)
        self.assertEqual(len(r["trace"]),1)
        self.assertEqual(r["routes"]["B4"],"accept")
        self.assertEqual(r["routes"]["full"],"reject")

    def test_clock(self):
        task=list(cases())[1][1]
        task["sources"][-1]["recorded"]="2026-06-01T00:00:00+00:00"
        a=dict(action="accept",citations=["x"])
        self.assertEqual(check(task,a),"reject")
        self.assertEqual(ablate(task,a,"recording"),"accept")

    def test_identity(self):
        task=list(cases())[3][1]
        a=dict(action="accept",citations=["x"])
        self.assertEqual(check(task,a),"reject")
        self.assertEqual(ablate(task,a,"finding"),"accept")
        self.assertEqual(tracker(task),"reject")

    def test_agreement(self):
        self.assertEqual(kappa([(1,1),(0,0)])["kappa"],1)
        self.assertIsNone(kappa([(1,1)])["kappa"])
