from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from research.phase4f_collect import locked, collect, verify, bound, Stop
from research.phase4f_cases import examples
from research.phase4f_proof import decision, lexical


class Contract(TestCase):
    def test_freeze_and_no_oracle(self):
        tasks=locked()
        self.assertEqual(len(tasks),72)
        for key,args in tasks:
            self.assertFalse({"reference","witness","events","family"} & set(args[1]))
            self.assertFalse(any({"kind","assertion"} & set(d) for d in args[1]["sources"]))
        with self.assertRaises(Stop):
            bound(15_000_000,1)

    def test_wrong_patient_and_out_of_cutoff(self):
        for field,value in (("patient","other"),("recorded","2030-01-01T00:00:00+00:00")):
            task=deepcopy(examples()[0]["task"])
            task["sources"][0][field]=value
            with self.assertRaises(ValueError):
                decision(task,lexical(task))

    def test_duplicate_extractions_abstain(self):
        task=examples()[0]["task"]
        a=lexical(task)
        self.assertEqual(decision(task,a+a)["action"],"human_review")

    def test_order_invariance(self):
        for row in examples():
            task=row["task"]
            original=decision(task,lexical(task))
            task["sources"].reverse()
            self.assertEqual(original,decision(task,lexical(task)))
            self.assertFalse(original["executed"])

    def test_mock(self):
        def mock(provider,body,count=False):
            if count:
                return {"input_tokens":1500}
            answer=dict(action="reject",label="insufficient",citations=["d"],next_step="check",explanation="fixture")
            if "events" in body["output_config"]["format"]["schema"]["properties"]:
                answer["events"]=[]
            return dict(model=body["model"],content=[dict(type="text",text=json.dumps(answer))],
                        usage=dict(input_tokens=1510,output_tokens=300),stop_reason="end_turn")
        with TemporaryDirectory() as temp,patch("urllib.request.OpenerDirector.open",side_effect=AssertionError):
            root=Path(temp)
            collect(root,mock,1)
            collect(root,mock,2)
            self.assertEqual(verify(root,locked()),(2,120400))

    def test_reopening_retains_history(self):
        from research.phase4f_proof import snapshot
        from research.phase4f_cases import note
        task=examples()[13]["task"]
        prior=lexical(task)
        self.assertEqual(snapshot(task,prior)["obligation"],"confirm_closure")
        task["sources"].append(note("rev",12,"A: Revised description.",actor="rad",patient=task["patient"],
                                    version=2,replaces="d"))
        value=snapshot(task,lexical(task))
        self.assertEqual(value["obligation"],"reopen_for_review")
        self.assertEqual(value["verdict"]["label"],"outdated")
        self.assertTrue(any(e["kind"]=="CLOSED" for e in value["history"]))
