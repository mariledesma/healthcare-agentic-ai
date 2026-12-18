"""Post-collection falsification probes. Hand-coded events isolate the frozen checker."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path

from research.phase4f_cases import note
from research.phase4f_proof import decision
from research.phase4f_design import ROOT, digest
from research.verification_study import write_new


def pairs():
    def record(key, day, kind, body, actor="svc", sign="yes", **metadata):
        return (note(key,day,"A: "+body,actor=actor,**metadata),
                dict(id=key,finding="A",kind=kind,assertion=sign))

    def probe(name, target, basis, sides):
        for side,(sources,label) in enumerate(sides):
            patient="PROBE-"+name
            task=dict(patient=patient,finding="A",cycle=1,exam="X",target=target,
                      cutoff=note("clock",20,"")["occurred"],
                      roster={"p":"clinician","q":"clinician","rad":"radiologist","svc":"service"},
                      sources=[dict(s,patient=patient) for s,_ in sources])
            yield dict(pair=name,side=side,task=task,events=[e for _,e in sources],
                       expected=label,basis=basis)

    report=record("d",0,"DOCUMENTED","Incidental lung opacity.","rad")
    plan=record("a",2,"RECOMMENDED","Repeat imaging advised.","rad")
    owner=record("b",1,"ASSIGNED","I assume responsibility.","p")
    scan=record("x",5,"PERFORMED","Acquisition complete.")
    review=record("v",6,"REVIEWED","I reviewed the result.","p",link="x")
    base=[report,plan,scan]
    denial=record("n",3,"RECOMMENDED","No repeat imaging is advised.","rad","no")
    yield from probe("advice_dispute","PERFORMED",
        "Opposing current advice leaves applicability disputed despite a real scan.",
        [(base,"supported"),(base+[denial],"withhold")])
    denied=record("n",3,"ASSIGNED","I explicitly deny responsibility.","p","no")
    chain=base+[owner,review]
    yield from probe("owner_dispute","REVIEWED",
        "A disputed owner cannot establish authorized review without reconciliation.",
        [(chain,"supported"),(chain+[denied],"withhold")])
    tied=record("other",1,"ASSIGNED","I assume responsibility.","q")
    yield from probe("simultaneous_owners","ASSIGNED",
        "A unique responsible party is required for this single-owner policy.",
        [([report,owner],"supported"),([report,owner,tied],"withhold")])
    conditional=record("a",2,"RECOMMENDED","Repeat imaging only if risk confirmed.","rad","conditional")
    def condition(day):
        return record("c",day,"CONDITION","Risk confirmed.","p",link="a")
    yield from probe("predicate_time","PERFORMED",
        "The linked condition must be satisfied before acquisition.",
        [([report,conditional,condition(day),scan],label)
         for day,label in [(4,"supported"),(7,"withhold")]])
    yield from probe("external_record","PERFORMED",
        "An outside acquisition confirmation must identify an external document.",
        [([report,owner,plan,record("x",5,"PERFORMED","I confirm outside acquisition.","p",external=value)],label)
         for value,label in [("signed-7","supported"),("","withhold")]])
    wrong=deepcopy(scan)
    wrong[0]["exam"]="Y"
    yield from probe("review_parent","REVIEWED",
        "A review link to acquisition for another examination is insufficient.",
        [(chain,"supported"),([report,plan,owner,wrong,review],"withhold")])
    yield from probe("owner_change","REVIEWED",
        "The previous owner's review does not meet the current-owner rule.",
        [(chain,"supported"),(chain+[record("q",4,"ASSIGNED","I take over.","q")],"withhold")])


def study():
    rows=list(pairs())
    spec=digest(rows)
    for r in rows:
        r["observed"]=decision(r["task"],r["events"])
        r["matches"]=(r["observed"]["label"]=="supported")== (r["expected"]=="supported")
    return dict(design_sha256=spec,rows=rows,failures=[r["pair"] for r in rows if not r["matches"]])


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    write_new(parser.parse_args().out,study())
