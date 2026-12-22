"""Unscored draft for prospective review. No model imports or answer key."""
from pathlib import Path
from random import Random
from research.phase4f_cases import note
from research.verification_study import write_new

SITES=["renal focus","lung opacity","adrenal lesion","liver nodule"]
FAMILIES=[
    ("availability","PERFORMED","Images acquired.",{"recorded":12}),
    ("booking","PERFORMED","Scan booked.",{"body":"Images acquired."}),
    ("review","REVIEWED","I received the scan.",{"body":"I reviewed the result."}),
    ("identity","PERFORMED","Images acquired.",{"finding":"B"}),
    ("lineage","RECOMMENDED","Signed replacement report. Finding persists.",{"version":2}),
    ("negation","PERFORMED","Acquisition uncertain.",{"body":"Scan never performed."}),
    ("receipt","ACKNOWLEDGED","Notification attempted.",{"body":"I acknowledge the recommendation."}),
    ("closure","CLOSED","I signed closure.",{"actor":"q"}),
]


def draft():
    rows=[]
    for i,(family,target,text,edit) in enumerate(FAMILIES):
        for j,site in enumerate(SITES):
            patient=f"Draft-{i}-{j}"
            def source(key,day,body,actor="p",**kw):
                return note(key,day,"A: "+body,actor=actor,patient=patient,**kw)
            common=[source("d",0,"Incidental "+site+".","rad"),
                    source("a",1,"Interval imaging advised.","rad"),
                    source("b",2,"I assume responsibility.")]
            if target=="REVIEWED":
                common.append(source("x",3,"Images acquired."))
            if target=="CLOSED":
                common.append(source("z",3,"No further imaging because stability is documented."))
            for altered,reverse in [(False,False),(True,False),(False,True),(True,True)]:
                change=edit if altered else {}
                last=source("m",4+j,change.get("body",text),change.get("actor","p"),
                            entered=change.get("recorded",4+j))
                if "finding" in change:
                    last["body"]="B: "+text
                if family=="lineage":
                    last=source("m",4+j,text,"rad",version=2,replaces="d" if altered else "unresolved")
                if target in ("CLOSED","ACKNOWLEDGED","REVIEWED"):
                    last["link"]={"CLOSED":"z","ACKNOWLEDGED":"a","REVIEWED":"x"}[target]
                docs=common+[last]
                rows.append(dict(family=family,patient=patient,target=target,cycle=1,exam="X",
                                 finding="A",cutoff=source("clock",10,"")["occurred"],
                                 roster={"p":"clinician","q":"clinician","rad":"radiologist"},
                                 sources=docs[::-1] if reverse else docs))
    return rows


if __name__=="__main__":
    items=draft()
    Random(470).shuffle(items)
    write_new(Path("evaluation/short_draft.json"),items)
