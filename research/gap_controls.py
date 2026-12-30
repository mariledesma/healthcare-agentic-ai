"""Authored mechanism tests only. Counterfactual unsafe releases never reach a caller."""
from copy import deepcopy
from research.phase4f_cases import examples, note
from research.gap_recovery import gate
from research.short_parity import eligible
from research.phase4f_proof import decision,lexical
from research.radiology import timestamp


def probes():
    for row in examples():
        t=row["task"]
        if row["key"] not in ("N02","N09","N16","N23","N27","N36"):
            continue
        for change in ("availability","finding","sequence","version","negation"):
            variant=deepcopy(t)
            scan=next(s for s in variant["sources"] if s["id"]=="x")
            if change=="availability":
                scan["recorded"]=note("clock",21,"")["recorded"]
            if change=="finding":
                scan["body"]="B: Images acquired."
            if change=="sequence":
                scan["occurred"]=note("clock",1,"")["occurred"]
            if change=="version":
                variant["sources"].append(note("v2",8,"A: Signed replacement. Persistent finding.",
                    patient=t["patient"],actor="rad",version=2,replaces="d"))
            if change=="negation":
                scan["body"]="A: Study never performed."
            yield row["key"],change,t,variant


def evaluate():
    out=[]
    for key,change,base,variant in probes():
        p=dict(action="accept",citations=[s["id"] for s in base["sources"]])
        view=eligible(variant)
        altered=deepcopy(view)
        if change=="availability":
            # Relax recording only, with execution still restricted to occurrence by cutoff.
            altered=deepcopy(variant)
            for s in altered["sources"]:
                if timestamp(s["recorded"])>timestamp(altered["cutoff"]):
                    s["recorded"]=altered["cutoff"]
        if change=="finding":
            for s in altered["sources"]:
                s["body"]="A:"+s["body"].partition(":")[2]
        remove={"sequence":"links","version":"version","negation":"semantic"}.get(change)
        result=decision(altered,lexical(altered),remove)
        out.append(dict(base=key,change=change,control=gate(base,p),full=gate(view,p),
                        relaxed=result["action"],without_gate=p["action"]))
    return out
