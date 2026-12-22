"""Generate private standalone HTML and aggregate independently returned ratings."""
import json
import secrets
import sys
from pathlib import Path
from collections import Counter
from research.short_v2 import packet, BASE, write_new
from research.short_agreement import OPTIONS, agreement

OPTIONS.update(temporal="yes no",event="yes no")


def read(path):
    return json.loads(path.read_text())


def create(folder, stage, rows):
    packet(rows,folder,stage,secrets.randbits(128))
    for name in ("reader1","reader2"):
        file=folder/(name+".json")
        forms=read(file)
        for r in forms:
            r["ratings"].update(temporal=None,event=None,evidence=[])
        file.write_text(json.dumps(forms))
        html=Path(__file__).with_name("reader.html").read_text()
        html=html.replace("OPTIONS",json.dumps(OPTIONS)).replace("READER",name)
        (folder/(name+".html")).write_text(html.replace("PACKET",json.dumps(forms).replace("<","\\u003c")))


def reconcile(folder,returned,resolutions):
    stats=agreement(folder,returned)
    ballots=[]
    for n in (1,2):
        mapping=read(folder/f"private{n}.json")
        ballots.append({mapping[r["id"]]:r["ratings"] for r in read(returned/f"reader{n}.json")})
    a,b=ballots
    final,issues={},{}
    for key in a:
        final[key]={}
        for axis in stats:
            x,y=a[key][axis],b[key][axis]
            if x==y and x in OPTIONS[axis].split():
                final[key][axis]=x
                continue
            issue=key+"/"+axis
            verdict=resolutions.get(issue)
            if verdict is None:
                issues[issue]=dict(readers=[x,y],value=None,basis="")
            elif verdict["value"] in OPTIONS[axis].split()+["missing","unevaluable"] and verdict["basis"].strip():
                final[key][axis]=verdict["value"]
            else:
                raise ValueError("Invalid adjudication")
    if issues:
        return dict(agreement=stats,unresolved=issues)
    joint=Counter()
    for r in final.values():
        if "decision" in r:
            joint[r["decision"]+"/"+r["justification"]]+=1
    valid=sum(joint[x+"/"+y] for x in ("yes","no") for y in ("yes","no"))
    hidden=joint["yes/no"]
    return dict(agreement=stats,labels=final,joint=dict(joint),
                hidden_correct=[hidden,hidden+joint["yes/yes"]],hidden_evaluable=[hidden,valid])


if __name__=="__main__":
    root=Path("private_review")
    if sys.argv[1]=="prepare":
        root.mkdir(mode=0o700,exist_ok=False)
        create(root/"source","source",[r for r in read(BASE/"design.json") if not r["permutation"]])
        rows=read(BASE/"practice/reader1.json")
        create(root/"practice","proposal",[dict(r,key=r["id"],task=r["case"]) for r in rows])
    else:
        stage,returned,out=sys.argv[1:4]
        fixes=read(Path(sys.argv[4])) if len(sys.argv)>4 else {}
        write_new(root/out,reconcile(root/stage,Path(returned),fixes))
