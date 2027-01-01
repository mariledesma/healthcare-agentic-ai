"""Anonymous offline artifact, explicitly scoped to dependence audit and paired calculations."""
from pathlib import Path
import json, zipfile
from research.acquisition_v3 import histories, challenges, inventory, paired
import inspect


def build():
    _,info=inventory()
    files={
        "states.json":json.dumps([dict(unit=k,cluster=info["cluster"][k],history=h,
                                      fixed=k in challenges()) for k,(h,_) in histories().items()],indent=2),
        "edges.json":json.dumps(info["links"],indent=2),
        "analysis.py":"from collections import defaultdict, Counter\nfrom random import Random\nimport json\n"+
        inspect.getsource(paired)+"""
states=json.load(open("states.json"))
links=json.load(open("edges.json"))
assert set(links.values())=={s["unit"] for s in states}
print("Endpoints, unique views, groups:",len(links),len(states),len(set(s["cluster"] for s in states)))
print("Fixed proposals:",sum(s["fixed"] for s in states))
print("Late histories:",sum(any(d["recorded"]>s["history"]["cutoff"] for d in s["history"]["sources"]) for s in states))
""",
        "README.txt":"""Synthetic acquisition study. Run python3 analysis.py from this directory.
The retrospective histories include later records. Apply occurrence <= recording <= cutoff
before prospective use. Edges map hashed endpoints to units. Cluster membership is supplied.
The paired function expects one row per unit with cluster, ratings.support, raw disposition and
two arm booleans (null means failure). No reference labels or outcomes in this pre-results package.
This package reproduces the sample audit and supplies the statistical function only.
""",
        "rubric.txt":Path("evaluation/solo/rubric.md").read_text().replace("[source register](../../docs/solo_sources.md)","the paper's source register")}
    with zipfile.ZipFile("solo_work/review-v3.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,text in files.items():
            if any(s in text.lower() for s in ("maria","github.com","/users/","sk-ant-","@")):
                raise ValueError("Review identifying text")
            z.writestr(zipfile.ZipInfo(name),text)


if __name__=="__main__":
    build()
