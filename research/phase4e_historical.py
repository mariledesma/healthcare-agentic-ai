"""Retrospective secondary analysis only. Pilot D was already disclosed during development."""
from argparse import ArgumentParser
from pathlib import Path
from research.phase4c_replay import archived_rows
from research.phase4e_analysis import assess, comparisons, summary
from research.pilot_d import ROOT, DATA, preflight, load_record, read, write_new
from research.pilot_d_audit import audit_spend


def historical():
    archive={"spending":audit_spend(),"rows":{}}
    cases=read(DATA)
    for name,source in [("B3","claude"),("local","local")]:
        rows=[]
        for row,(key,args),old in zip(cases,preflight(),archived_rows(source),strict=True):
            rec=load_record(ROOT/source/(key+".json"),key,args)
            new=assess(row,rec)
            if new["arms"]["after"]!=old["arms"]["after"] or new["generated"]!=old["generated"]:
                raise ValueError("Prior replay drift")
            rows.append(new)
        archive["rows"][name]=rows
    for cohort in ("scheduled","matched"):
        include=[i for i in range(len(cases)) if cohort=="scheduled" or
                 all(items[i]["generated"] for items in archive["rows"].values())]
        selected={a:[items[i] for i in include] for a,items in archive["rows"].items()}
        archive[cohort]=dict(arms={a:summary(items) for a,items in selected.items()},deltas=comparisons(selected))
    return archive


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--out",required=True,type=Path)
    write_new(parser.parse_args().out,historical())
