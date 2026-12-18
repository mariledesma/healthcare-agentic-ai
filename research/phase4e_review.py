"""Prepare masked explanation review and measure errors hidden by withholding."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
from research.phase4e_collect import ROOT, load_record, read, plan, digest
from research.phase4d_score import ROOT as LOCAL, records, write_new, rate
from research.phase4e_analysis import analyze


def review():
    labels=read(ROOT/"judgments.json")
    result=analyze(labels)
    if digest(result)!=digest(read(ROOT/"comparison.json")):
        raise ValueError("Archived replay changed")
    labels["local"]=read(LOCAL/"explanation_audit.json")
    rows,tasks=plan()
    entries=[]
    for k,args in tasks:
        rec=load_record(ROOT/"claude"/(k+".json"),k,args)
        entries.append((k[-2:],k[:3],args,rec))
    for row,args,rec in records():
        entries.append(("local",rec["key"],args,rec))
    packet,linkage={},{}
    Random(6329).shuffle(entries)
    for model,key,args,rec in entries:
        if rec["output"] is None:
            continue
        token=f"item-{len(packet)+1:03}"
        # Remove index fields, synthetic patient IDs and model information.
        payload={k:v for k,v in args[1].items() if k not in ("report_index","exam_ids")}
        payload["events"]=[{k:v for k,v in event.items() if k!="patient_id"} for event in payload["events"]]
        output=rec["output"]
        if labels[model][key]["answer_sha256"]!=digest(output):
            raise ValueError("Unbound audit")
        linkage[token]=dict(arm=model,case=key,answer_sha256=digest(output))
        packet[token]=dict(task=payload,response=output,grounded=None,basis=None,unclear_policy=None)
    stats={}
    for name,items in result["rows"].items():
        for cohort,group in (("core",items[:24]),("challenge",items[24:])):
            if not group:
                continue
            unsupported=[r for r in group if set(r["reference"]["classes"])!={"supported"}]
            withheld=[r for r in unsupported if r["arms"]["raw"]["action"] not in (None,"accept")]
            def correct(r):
                return r["arms"]["raw"]["classes"]==r["reference"]["classes"]
            def grounded(r):
                return labels[name][r["key"]]["grounded"]
            failed=[r["key"] for r in withheld if not (correct(r) and grounded(r))]
            stats[name+"_"+cohort]=dict(withheld=[len(withheld),len(unsupported)],
                correct_classes=rate(withheld,correct),grounded=rate(withheld,grounded),
                both=rate(withheld,lambda r:correct(r) and grounded(r)),failed_ids=failed)
    return dict(packet=packet,coordinator_only=linkage,withholding=stats)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    out=p.parse_args().out
    items=review()
    out.mkdir(parents=True,exist_ok=False)
    for name,data in items.items():
        write_new(out/(name+".json"),data)
