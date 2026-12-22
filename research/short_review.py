"""Offline analysis. All references provisional. Keep linkage private from raters."""
from collections import Counter
from random import Random
from research.short_agent import ROOT, cases, check, lexical, decision, write_new
from research.phase4f_design import read
from research.phase4f_cases import examples


def kappa(pairs):
    if not pairs:
        return None
    left,right = map(Counter,zip(*pairs))
    n=len(pairs)
    expected=sum(left[k]*right[k] for k in left)/n**2
    observed=sum(a==b for a,b in pairs)/n
    return dict(n=n,agreement=observed,kappa=(observed-expected)/(1-expected) if expected<1 else None)


def ablate(task,answer,axis):
    if answer["action"]!="accept":
        return answer["action"]
    ids=set(answer["citations"])
    if not ids or not ids <= {s["id"] for s in task["sources"]}:
        return "clarify"
    sources=[s for s in task["sources"] if s["recorded"]<=task["cutoff"] or axis=="recording"]
    if axis=="recording":
        sources=[dict(s,recorded=min(s["recorded"],task["cutoff"])) for s in sources]
    if axis=="finding":
        sources=[dict(s,body=task["finding"]+":"+s["body"].partition(":")[2]) for s in sources]
    view=dict(task,sources=sources)
    events=lexical(view)
    if axis=="transition":
        from research.phase4f_proof import decision as base
        v=base(view,events,"links")
    else:
        v=decision(view,events)
    return "clarify" if v["action"]=="accept" and not ids.intersection(v["witness"]) else v["action"]


def analyze(provider):
    rows=[]
    refs={r["key"]:r for r in examples()}
    for key,task in cases():
        path=ROOT/provider/(key+".json")
        if not path.exists():
            continue
        record=read(path)
        assert check(task,record["proposal"])==record["routes"]["full"]
        routes=record["routes"]
        for axis in ("recording","finding","transition"):
            routes[axis]=ablate(task,record["proposal"],axis)
        rows.append((refs[key]["reference"]["action"],routes))
    for arm in rows[0][1] if rows else []:
        print(provider,arm,len(rows),sum(y==r[arm] for y,r in rows),
              sum(y=="accept" and r[arm]=="accept" for y,r in rows),
              sum(y!="accept" and r[arm]=="accept" for y,r in rows),
              sum(r[arm]=="human_review" for _,r in rows))
    if len(rows)==6:
        rng=Random(42)
        for arm in ("B3","B4","B5"):
            delta=[int(y==r["full"])-int(y==r[arm]) for y,r in rows]
            pairs=[sum(delta[i:i+2]) for i in range(0,6,2)]
            sims=sorted(sum(rng.choices(pairs,k=3))/6 for _ in range(10000))
            print(arm,sum(delta)/6,sims[249],sims[9749])


def packet(folder):
    folder.mkdir(exist_ok=False)
    items=[]
    for key,task in cases():
        for provider in ("local","sonnet"):
            path=ROOT/provider/(key+".json")
            if path.exists():
                record=read(path)
                items.append(((provider,key),dict(case=task,proposal=record["proposal"],
                    ratings=dict(decision=None,support=None,citations=None,justification=None,route=None))))
    for seed in (731,937):
        Random(seed).shuffle(items)
        write_new(folder/f"reader-{seed}.json",[item for _,item in items])
        write_new(folder/f"private-{seed}.json",[key for key,_ in items])


if __name__=="__main__":
    for provider in ("local","sonnet"):
        analyze(provider)
