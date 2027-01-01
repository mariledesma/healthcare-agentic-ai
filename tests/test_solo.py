from unittest import TestCase
from research.solo_agent import episode
from research.solo_reference import checked, validate
from research.solo_results import joint
from research.language import charts
from research.context_score import score
from research.context_trial import ROOT, read


class Solo(TestCase):
    def test_agent(self):
        seen=[]
        def ask(stage,prompt,data,schema):
            if stage.startswith("read"):
                seen.append(len(data["observations"]))
                return dict(read=["r","a"] if stage=="read0" else ["x"] if stage=="read1" else [],gap="fixture")
            return dict(action="accept",label="supported",citations=["r","a","x"],explanation="fixture")
        result=episode(next(charts())[1],ask)
        self.assertEqual(seen,[0,2,3])
        self.assertEqual(result["stop"],"finish")
        self.assertTrue(result["advisory_release"])
        self.assertFalse(result["executed"])

    def test_guessed_citation(self):
        def ask(stage,prompt,data,schema):
            if stage.startswith("read"):
                return dict(read=["r"] if stage=="read0" else [],gap="fixture")
            return dict(action="accept",label="supported",citations=["r","a","x"],explanation="fixture")
        result=episode(next(charts())[1],ask)
        self.assertFalse(result["advisory_release"])

    def test_empty_audit_never_locks(self):
        self.assertEqual(len(checked()),44)
        with self.assertRaises(ValueError):
            validate([])

    def test_four_cells(self):
        labels={i:dict(route="accept") for i in range(5)}
        decisions={i:dict(raw="accept" if i<2 else "reject") for i in labels}
        notes={i:dict(validity=v,basis="fixture") for i,v in enumerate(
            ["valid","invalid","valid","invalid","missing"])}
        result=joint(labels,decisions,notes)
        self.assertEqual(result["hidden_correct"],[1,2])
        self.assertEqual(result["hidden_evaluable"],[1,4])
        self.assertEqual(result["excluded"]["missing"],1)

    def test_archived_context(self):
        self.assertEqual(read(ROOT/"score.json"),score())

    def test_secondary_inventory(self):
        from pathlib import Path
        import gzip
        from tempfile import TemporaryDirectory
        from research.secondary_check import inventory
        from datetime import datetime
        with TemporaryDirectory() as d:
            root=Path(d)
            self.assertEqual(inventory(root,"radnli"),dict(dev=False,test=False))
            (root/"radnli_test_v1.jsonl").write_text("not a record")
            self.assertTrue(inventory(root,"radnli")["test"])
            for name,content in [
                ("radiology","subject_id,hadm_id,note_id,note_type,charttime,storetime,text\n1,1,r,R,2020-02-01 00:00:00,2021-01-01 00:00:00,fixture"),
                ("radiology_detail","subject_id,note_id,field_name,field_value\n1,r,parent_note_id,z"),
                ("poe","subject_id,hadm_id,poe_id,ordertime,order_type\n1,1,1,,fixture")]:
                with gzip.open(root/(name+".csv.gz"),"wt") as f:
                    f.write(content)
            result=inventory(root,"mimic",datetime(2020,3,1))
            self.assertEqual(result,dict(future=1,detail_rows=1,lineage_candidates=1,orders_unknown_availability=1))
