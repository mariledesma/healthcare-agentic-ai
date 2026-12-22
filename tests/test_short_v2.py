import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from research.short_v2 import build,BASE
from research.short_parity import paired_generation,compare,independent
from research.short_agreement import agreement
from research.short_agent import cases


class Protocol(TestCase):
    def test_design(self):
        rows=build()
        self.assertEqual(rows,json.loads((BASE/"design.json").read_text()))
        self.assertEqual(len({r["key"] for r in rows}),128)
        self.assertEqual(len({r["task"]["patient"] for r in rows}),32)
        for a,b,c,d in zip(*[iter(rows)]*4):
            x,y=a["task"]["sources"],c["task"]["sources"]
            self.assertEqual(x,b["task"]["sources"][::-1])
            self.assertEqual(y,d["task"]["sources"][::-1])
            if a["family"]=="replacement":
                self.assertEqual(x,y[:-1])
            else:
                self.assertEqual(x[:-1],y[:-1])
                self.assertEqual(sum(x[-1][k]!=y[-1][k] for k in x[-1]),1)

    def test_authority(self):
        t=list(cases())[1][1]
        for action in ("reject","accept"):
            r=compare(t,dict(action=action,citations=["d"]),lambda *args:dict(action="accept"))
            self.assertEqual(r["model_veto"],action)
            self.assertEqual(r["event_veto"],"clarify" if action=="accept" else action)
            self.assertEqual(r["event_revision"],r["model_revision"])

    def test_control(self):
        task=list(cases())[1][1]
        calls={}
        def ask(name,prompt,data,schema):
            calls[name]=data
            if name.startswith("read"):
                return dict(tool="reports" if name=="read0" else "finish",gap="example")
            return dict(action="reject",citations=[])
        paired_generation(task,ask)
        self.assertEqual(calls["direct"],calls["review"]["case"])
        self.assertLess(len(calls["agent"]["sources"]),len(task["sources"]))
        self.assertNotIn("family",calls["direct"])

    def test_late(self):
        t=list(cases())[1][1]
        t["sources"][-1]["recorded"]="2027-01-01T00:00:00+00:00"
        self.assertEqual(independent(t),"reject")
        r=compare(t,dict(action="accept",citations=["d","a","x"]),lambda *args:dict(action="accept"))
        self.assertEqual(r["event_veto"],"reject")
        self.assertEqual(r["citation"],"accept")

    def test_blinding_and_agreement(self):
        for stage,n in (("source",64),("practice",12)):
            folder=BASE/stage
            with TemporaryDirectory() as tmp:
                for i in (1,2):
                    name=f"reader{i}.json"
                    rows=json.loads((folder/name).read_text())
                    self.assertEqual(len(rows),n)
                    for row in rows:
                        self.assertNotIn("family",row["case"])
                        self.assertNotIn("provider",row)
                        self.assertEqual("proposal" in row,stage=="practice")
                        row["ratings"].update(support="supported",route="accept",basis="fixture",evidence=[])
                        if stage=="practice":
                            row["ratings"].update(decision="yes",citations="yes",justification="missing")
                    (Path(tmp)/name).write_text(json.dumps(rows))
                report=agreement(folder,Path(tmp))
                self.assertEqual(report["route"]["agreement"]["agreement"],1)
                if stage=="practice":
                    self.assertEqual(report["justification"]["excluded"],12)
                (Path(tmp)/name).write_text(json.dumps(rows[:-1]))
                with self.assertRaises(ValueError):
                    agreement(folder,Path(tmp))
