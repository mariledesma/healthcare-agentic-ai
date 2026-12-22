"""Unlabelled acquisition challenge and two-pass review. No model or scorer."""
from copy import deepcopy
from pathlib import Path
from random import Random
import json
from research.phase4f_cases import note
from research.provenance import digest
from research.verification_study import write_new

BASE = Path("evaluation/short_v2")
FAMILIES = ("availability","booking","finding","chronology","replacement","denial","episode","outside")
SITES = ("left adrenal density","upper pole renal lesion","apical nodule","hepatic focus")


def build():
    rows=[]
    for i,family in enumerate(FAMILIES):
        for j,site in enumerate(SITES):
            patient=f"SV2-{i*4+j+1:03}"
            def source(key,day,body,actor="svc",**kw):
                return note(key,day,body,actor=actor,patient=patient,**kw)
            docs=[source("r",0,"A: Incidental "+site+".","rad"),
                  source("b",1,"A: I assume responsibility.","p"),
                  source("a",2+j,"A: Interval imaging advised.","rad"),
                  source("u",1,"B: Additional incidental opacity.","rad")]
            # Vary irrelevant records, spelling, provenance and document order by history.
            contexts=[
                [source("o",3,"A: Imaging order signed.","p")],
                [source("t",3,"A: Prior slot booked."),source("c",4,"A: Slot canceled.",link="t")],
                [source("z",5,"A: Images acquired.",cycle=2)],
                [source("k",6,"A: I acknowledge the recommendation.","p",link="a"),
                 source("y",7,"A: Study performed.",exam="Y")]]
            docs.extend(contexts[j])
            body=("Images acquired.","Study performed.","Image acquisition completed.",
                  "The study was carried out in full.")[j]
            scan=source("x",7,"A: "+body)
            if family=="outside":
                scan.update(actor="p",external="outside-42",body="A: I confirm external acquisition.")
            if family=="denial":
                scan["body"]="A: Examination status unknown."
            docs.append(scan)
            alt=deepcopy(docs)
            changed=alt[-1]
            if family=="availability":
                changed["recorded"]=source("clock",12,"")["occurred"]
            elif family=="booking":
                changed["body"]="A: Appointment booked."
            elif family=="finding":
                changed["body"]="B"+scan["body"][1:]
            elif family=="chronology":
                changed["occurred"]=source("clock",1,"")["occurred"]
            elif family=="replacement":
                alt.append(source("v",6,"A: Signed replacement interpretation. Lesion persists.",
                                  "rad",version=2,replaces="r"))
            elif family=="denial":
                changed["body"]="A: Examination never performed."
            elif family=="episode":
                changed["cycle"]=3
            elif family=="outside":
                changed["actor"]="q"
            for intervention,records in enumerate((docs,alt)):
                for permutation in (0,1):
                    ordered=deepcopy(records)
                    if permutation:
                        ordered.reverse()
                    task=dict(patient=patient,finding="A",cycle=1,exam="X",target="PERFORMED",
                              cutoff=source("clock",10,"")["occurred"],sources=ordered,
                              roster={"p":"clinician","q":"clinician","svc":"service","rad":"radiologist"})
                    rows.append(dict(key=digest(task)[:16],family=family,intervention=intervention,
                                     permutation=permutation,task=task))
    return rows


def packet(rows, folder, stage, seed):
    """Coordinator retains linkage. Both readers see the same cases in different order."""
    if stage not in ("source","proposal"):
        raise ValueError("Unknown stage")
    folder.mkdir(exist_ok=False)
    for reader in (1,2):
        rng=Random(seed+reader)
        linkage={}
        forms=[]
        for row in rows:
            task=deepcopy(row["task"])
            code=f"{rng.getrandbits(64):016x}"
            task["patient"]=code
            for s in task["sources"]:
                if s["patient"]!=row["task"]["patient"]:
                    raise ValueError("Patient mismatch")
                s["patient"]=code
            linkage[code]=row["key"]
            fields=["support","route","evidence","basis"]
            entry=dict(id=code,case=task)
            if stage=="proposal":
                entry["proposal"]={k:row["proposal"][k] for k in ("action","label","citations","explanation")}
                fields+=["decision","citations","justification"]
            entry["ratings"]=dict.fromkeys(fields)
            forms.append(entry)
        rng.shuffle(forms)
        write_new(folder/f"reader{reader}.json",forms)
        write_new(folder/f"private{reader}.json",linkage)


def prepare():
    rows=build()
    write_new(BASE/"design.json",rows)
    # Source labels transfer across order permutations only after adjudication.
    packet(rows[::2],BASE/"source","source",411)
    pilot=[]
    for provider in ("local","sonnet"):
        root=Path("results/radiology/short")/provider
        for path in sorted(root.glob("N??.json")):
            record=json.loads(path.read_text())
            from research.short_agent import cases
            pilot.append(dict(key=provider+path.stem,task=dict(cases())[path.stem],proposal=record["proposal"]))
    packet(pilot,BASE/"practice","proposal",821)


if __name__=="__main__":
    prepare()
