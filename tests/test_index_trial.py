import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from research.index_trial import cases,episode,ROOT
from research.review_kit import create,reconcile,read
from research.short_statistics import contrasts


class Trial(TestCase):
    def test_archive(self):
        for key,task in cases():
            def ask(step,prompt,data,schema):
                base=ROOT/"sonnet"/(key+"-"+step)
                body=read(base.with_suffix(".input.json"))
                self.assertEqual(data,json.loads(body["messages"][0]["content"]))
                self.assertEqual(body["system"],prompt)
                self.assertEqual(body["output_config"]["format"]["schema"],schema)
                if base.with_suffix(".reuse.json").exists():
                    base=base.parent/read(base.with_suffix(".reuse.json"))["source"].replace(".input.json","")
                return json.loads(read(base.with_suffix(".reply.json"))["raw"]["content"][-1]["text"])
            self.assertEqual(episode(task,ask),read(ROOT/"sonnet"/(key+".json")))

    def test_masked(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)/"original"
            create(base,"source",[dict(task=t,key=k) for k,t in cases()])
            for i in (1,2):
                html=(base/f"reader{i}.html").read_text()
                for label in ("DEV-RIS","sonnet","reference","private1.json","PACKET"):
                    self.assertNotIn(label,html)
                rows=read(base/f"reader{i}.json")
                for row in rows:
                    row["ratings"].update(support="supported",route="accept",basis="software fixture",
                                         temporal="yes",event="yes" if i==1 else "no")
                (Path(tmp)/f"reader{i}.json").write_text(json.dumps(rows))
            issues=reconcile(base,Path(tmp),{})["unresolved"]
            self.assertEqual(len(issues),2)
            final=reconcile(base,Path(tmp),{k:dict(value="unevaluable",basis="fixture") for k in issues})
            self.assertEqual(len(final["labels"]),2)

    def test_clustering(self):
        rows=[dict(key=i,patient=i//2,family=1,permutation=0,route="reject",support="insufficient",
                   raw="accept",a="reject",b="accept") for i in range(4)]
        report=contrasts(rows,"a","b",100)
        self.assertEqual(report["accuracy"]["patient"]["clusters"],2)
        self.assertIsNone(report["accuracy"]["family"]["interval"])
        self.assertIsNone(report["retention"]["difference"])
        self.assertTrue(report["unsupported"]["patient"]["degenerate"])

    def test_packet_javascript(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("Node unavailable")
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/"forms"
            create(folder,"source",[dict(task=t,key=k) for k,t in cases()])
            script=(folder/"reader1.html").read_text().split("<script>")[1].split("</script>")[0]
            harness="""
class Element {
    constructor(){this.children=[]}
    append(c){this.children.push(c)}
    replaceChildren(){this.children=[]}
    add(c){this.append(c)}
    click(){}
}
const panel=new Element(),file=new Element();
const document={createElement:()=>new Element(),getElementById:()=>new Element()};
const Option=class{};
"""
            checks="""
if (!panel.children.length || data.length!==2) throw Error("Empty form");
show(1); if(i!==1)throw Error("Navigation");
save();
"""
            subprocess.run(["node"],input=harness+script+checks,text=True,check=True)
