"""Paired history bootstrap for a single provider and prespecified authority."""
from collections import defaultdict
from random import Random

ROUTES={"accept","reject","clarify","human_review"}


def contrasts(rows,left,right,draws=10000):
    """One primary row per state, including failed attempts (None)."""
    if not rows or len({r["key"] for r in rows})!=len(rows):
        raise ValueError("Empty or duplicate observations")
    for r in rows:
        if r["permutation"] or r["route"] not in ROUTES or r["support"] not in (
                "supported","insufficient","contradicted","conflicting","outdated"):
            raise ValueError("Unresolved or non-primary row")
        if any(r[k] not in ROUTES | {None} for k in (left,right,"raw")):
            raise ValueError("Invalid route")
    outcomes={
        "unsupported":(lambda r:r["support"]!="supported",lambda v,r:v=="accept"),
        "unsupported_raw_accepts":(lambda r:r["support"]!="supported" and r["raw"]=="accept",
                                   lambda v,r:v=="accept"),
        "retention":(lambda r:r["route"]=="accept",lambda v,r:v=="accept"),
        "accuracy":(lambda r:True,lambda v,r:v==r["route"]),
        "unnecessary_review":(lambda r:r["route"]!="human_review",lambda v,r:v=="human_review"),
        "review":(lambda r:True,lambda v,r:v=="human_review"),
        "failed":(lambda r:True,lambda v,r:v is None)}
    report={}
    for name,(include,hit) in outcomes.items():
        group=[r for r in rows if include(r)]
        n=len(group)
        a,b=[sum(hit(r[k],r) for r in group) for k in (left,right)]
        result=dict(left=[a,n],right=[b,n],difference=(a-b)/n if n else None)
        for unit in ("patient","family"):
            blocks=defaultdict(list)
            for r in group:
                blocks[r[unit]].append(int(hit(r[left],r))-int(hit(r[right],r)))
            samples=[(sum(x),len(x)) for x in blocks.values()]
            rng=Random(42)
            sims=[]
            if len(samples)>1:
                for _ in range(draws):
                    changes,sizes=zip(*rng.choices(samples,k=len(samples)))
                    sims.append(sum(changes)/sum(sizes))
                sims.sort()
            result[unit]=dict(clusters=len(samples),interval=[sims[int(.025*draws)],sims[int(.975*draws)]] if sims else None,
                              degenerate=bool(sims and sims[0]==sims[-1]))
        report[name]=result
    return report
