from unittest import TestCase
from research.gap_trial import roster
from research.gap_recovery import recover
from research.phase4f_cases import examples


class Recovery(TestCase):
    def run_case(self,task):
        def ask(step,prompt,data,schema):
            if step=="plan":
                self.assertNotIn("future",str(data))
                return dict(tool="exam",gap="occurrence")
            self.assertNotIn("future",str(data))
            return dict(action="accept",label="supported",explanation="fixture",
                        citations=[s["id"] for t in data["reads"] for s in t["records"]])
        result=recover(task,dict(action="clarify",label="insufficient",citations=[]),ask)
        self.assertLessEqual(len(result["trace"]),4)
        self.assertFalse(result["verification"]["executed"])
        return result

    def test_late(self):
        t=examples()[1]["task"]
        t["sources"][-1].update(id="future",recorded="2030-01-01T00:00:00+00:00")
        self.assertNotEqual(self.run_case(t)["action"],"accept")
        with self.assertRaises(ValueError):
            recover(t,dict(citations=["future"]),None)

    def test_unsafe_revision(self):
        for n in (1,10,15,24,28,29,35):
            r=self.run_case(examples()[n-1]["task"])
            self.assertNotEqual(r["action"],"accept")
            if n in (24,29):
                self.assertEqual(r["action"],"human_review")

    def test_external(self):
        r=self.run_case(examples()[29]["task"])
        self.assertEqual(r["action"],"accept")
        self.assertIn("authority",[x["tool"] for x in r["trace"]])
        self.assertNotIn("authority",[x["tool"] for x in self.run_case(examples()[1]["task"])["trace"]])

    def test_no_call(self):
        t=examples()[1]["task"]
        self.assertEqual(recover(t,dict(action="accept",label="supported",citations=["d","a","x"]),None)["stop"],"verified")

    def test_archive(self):
        from research.gap_analysis import rows
        self.assertEqual(len(list(rows("sonnet"))),12)

    def test_authored_controls(self):
        from research.gap_controls import evaluate
        rows=evaluate()
        self.assertEqual(len(rows),30)
        for r in rows:
            self.assertEqual((r["control"],r["full"],r["relaxed"]),("accept","reject","accept"))
