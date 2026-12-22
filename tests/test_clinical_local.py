import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from research.clinical_local import ROOT, private, run, score, adjudicate, histories, stamp, visibility
import json


class LocalTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.day = "2101-01-01 00:00:00"
        self.later = "2101-01-03 00:00:00"

    def test_visibility(self):
        for value, expected in [("", "unknown"), ("2100-01-01 00:00:00","inconsistent"),
                                (self.later,"future"), (self.day,"visible")]:
            self.assertEqual(visibility(dict(charttime=self.day, storetime=value),stamp(self.day)),expected)

    def test_lineage(self):
        files = dict(radiology=f"""subject_id,hadm_id,note_id,note_type,charttime,storetime,text
1,2,d,RR,{self.day},{self.day},Recommend imaging
1,2,a,AR,{self.day},{self.later},No follow-up
2,2,x,RR,{self.day},{self.day},Incidental lesion
""", radiology_detail="subject_id,note_id,field_name,field_value\n1,a,parent_note_id,d\n",
                     poe="subject_id,hadm_id,poe_id,ordertime,order_type\n")
        for name, data in files.items():
            with gzip.open(self.root/(name+".csv.gz"),"wt") as f:
                f.write(data)
        early, late = [histories(self.root,{"1"},stamp(d))["notes"] for d in (self.day,self.later)]
        self.assertEqual([n["note_id"] for n in early],["d"])
        self.assertEqual(len(late),2)
        target="RECOMMENDED"
        a,b=[dict(note_id=n["note_id"],subject_id="1",span=list(n["candidates"][0]["span"]),
                  finding="A",target=target,sign=s) for n,s in zip(late,["yes","no"])]
        assertions=[a,b,dict(a,finding="B")]
        self.assertEqual(adjudicate(early,assertions,"1","A",target),"supported")
        self.assertEqual(adjudicate(late,assertions,"1","A",target),"conflicting")
        b.update(supersedes="d",authorized=True)
        self.assertEqual(adjudicate(late,assertions,"1","A",target),"contradicted")
        self.assertEqual(adjudicate(late,assertions,"1","B",target),"supported")
        for kind in ["PERFORMED","ACKNOWLEDGED","CLOSED"]:
            self.assertEqual(adjudicate(late,[dict(a,target=kind)],"1","A",kind),"insufficient")

    def test_scope(self):
        for root,name in [(ROOT,"x"),(self.root,"../x")]:
            with self.assertRaises(ValueError):
                private(root,name)
        (self.root/"link").symlink_to(ROOT/"README.md")
        with self.assertRaises(ValueError):
            private(self.root,"link")

    def test_benchmark(self):
        r=score({"a":"neutral","b":"entailment","c":"contradiction"},{"a":"contradiction","c":"entailment"})
        self.assertEqual(r["neutral_as_contradiction"],[1,1])
        self.assertEqual(r["unsupported_accepted"],[1,2])
        self.assertEqual(r["accuracy"],[0,3])
        self.assertEqual(r["matrix"]["entailment"]["invalid"],1)

    def test_split(self):
        row=dict(pair_id="1",sentence1="Example.",sentence2="Example.",gold_label="entailment")
        (self.root/"radnli_dev_v1.jsonl").write_text(json.dumps(row))
        run(self.root,"prepare","dev",None)
        self.assertNotIn("gold_label",(self.root/"dev.prepare.json").read_text())
        with self.assertRaises(FileExistsError):
            run(self.root,"prepare","dev",None)
        (self.root/"dev.predictions.jsonl").write_text(json.dumps(dict(pair_id="1",split="test",prediction="neutral")))
        with self.assertRaises(ValueError):
            run(self.root,"score","dev",None)
