import unittest
from research.typed import primary, episode, ARMS
from research.language import charts, reconstruct
from research.phase4f_proof import lexical


def accept():
    return dict(action="accept",label="supported",citations=["r","a","x"],explanation="fixture")


class TypedTest(unittest.TestCase):
    def setUp(self):
        self.task = next(charts())[1]

    def test_provenance(self):
        rows = [dict(e,quote=s["body"],recorded="spoof") for e,s in
                zip(lexical(self.task),self.task["sources"])]
        result = reconstruct(self.task, dict(events=rows))
        self.assertEqual(result["verdict"]["action"],"accept")
        self.assertFalse(result["verdict"]["executed"])
        self.assertEqual(result["events"][0]["recorded"],self.task["sources"][0]["recorded"])
        for invalid in (rows[1:], rows+rows[:1], rows[:-1]+[dict(rows[-1],quote="not in chart")],
                        rows[:-1]+[dict(rows[-1],finding="B")]):
            with self.assertRaises(ValueError):
                reconstruct(self.task,dict(events=invalid))

    def test_observation_bound_and_conflict(self):
        def ask(step,prompt,data,schema):
            if "choices" not in data:
                return accept()
            if step.startswith("full"):
                return dict(tool="finish",gap="done")
            if not data["prior"]:
                return dict(tool="log",gap="need acquisition")
            self.assertIn("x",[r["id"] for r in data["records"]])
            self.assertNotIn("log",data["choices"])
            return dict(tool="correction",gap="check conflict")
        r = episode(list(charts())[8][1],ask)
        for arm in ARMS:
            self.assertEqual(r["arms"][arm]["action"],"human_review")
            self.assertLessEqual(len(r["arms"][arm]["trace"]),2)

    def test_no_unseen_acceptance(self):
        def ask(step,prompt,data,schema):
            if "choices" in data:
                return dict(tool="finish",gap="early")
            return accept()
        r = episode(self.task,ask)
        for arm in ("generic","typed"):
            self.assertNotEqual(r["arms"][arm]["action"],"accept")
        self.assertEqual(r["arms"]["full"]["action"],"accept")

    def test_primary_equivalent_authority(self):
        received = []
        def ask(step,prompt,data,schema):
            received.append(data)
            return accept()
        self.task["sources"][-1]["recorded"]="2029-05-01T00:00:00Z"
        row=primary(self.task,accept(),ask)
        self.assertEqual(len(received),2)
        self.assertEqual(received[0],received[1])
        self.assertNotIn("x",[s["id"] for s in received[0]["case"]["sources"]])
        self.assertFalse(row["event"])
        self.assertFalse(row["citation"])
        row=primary(self.task,dict(accept(),action="reject"),ask)
        self.assertFalse(any(row[a] for a in ("event","citation","plain","rubric")))
        self.assertEqual(len(received),2)

    def test_archived_proposals_and_accounting(self):
        from research.typed_analysis import report
        from research.typed_review import proposals
        result=report()
        self.assertLessEqual(result["totals"]["usd"],.75)
        self.assertEqual(len(result["extraction"]["rows"]),10)
        self.assertEqual(len(result["recovery"]["rows"]),10)
        self.assertEqual(len(result["probe"]["rows"]),4)
        self.assertEqual(len(result["veto"]["rows"]),12)
        for row in result["veto"]["rows"]:
            self.assertEqual(set(row["reviews"]), {"plain","rubric"} if row["raw"]=="accept" else set())
        self.assertTrue(all(row["proposal"]["explanation"] for row in proposals()))
