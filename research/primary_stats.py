"""Release estimands. Call offline only on authorized, independently locked labels."""
from collections import defaultdict
from random import Random
from research.primary_ready import expand


def paired(rows, left, right, draws=10000):
    if len({r["unit"] for r in rows}) != len(rows):
        raise ValueError("Duplicate unit")
    blocks=defaultdict(list)
    for r in rows:
        for k in (left,right):
            if r[k] is not None and type(r[k]) is not bool:
                raise ValueError("Expected boolean release or failure")
        blocks[r["cluster"]].append(r)
    result={}
    for allowed in (False,True):
        for subset in ("all","approvals","complete"):
            def selected(r):
                if (r["ratings"]["support"]=="supported") != allowed:
                    return False
                if subset=="approvals":
                    return r["raw"]=="accept"
                if subset=="complete":
                    return None not in (r["raw"],r[left],r[right])
                return True
            group=list(filter(selected,rows))
            n=len(group)
            changes=[int(r[left] is True)-int(r[right] is True) for r in group]
            strata=[]
            for block in blocks.values():
                members=list(filter(selected,block))
                strata.append((sum(int(r[left] is True)-int(r[right] is True) for r in members),len(members)))
            rng=Random(42)
            estimates=[]
            if n:
                for _ in range(draws):
                    numer,denom=zip(*rng.choices(strata,k=len(strata)))
                    if sum(denom):
                        estimates.append(sum(numer)/sum(denom))
            estimates.sort()
            informative=sum(size>0 for _,size in strata)
            key=("retention" if allowed else "unsupported")+"_"+subset
            result[key]=dict(n=n,clusters=informative,
                left_only=changes.count(1),right_only=changes.count(-1),
                difference=sum(changes)/n if n else None,
                arms={arm:dict(releases=sum(r[arm] is True for r in group),
                               failures=sum(r[arm] is None for r in group),
                               upper_count=sum(r[arm] is not False for r in group)) for arm in (left,right)},
                undefined_draws=draws-len(estimates), degenerate=len(set(estimates))<=1,
                interval=[estimates[int(q*len(estimates))] for q in (.025,.975)]
                         if informative>1 and estimates else None)
    return result


def analyze(labels, decisions, draws=10000):
    pairs=expand(labels)
    if set(labels)!=set(decisions):
        raise ValueError("Include every unit, even if generation failed")
    for r in pairs:
        d=decisions[r["unit"]]
        if d["raw"] not in (None,"accept","reject","clarify","human_review"):
            raise ValueError("Unknown proposal")
        for k in ("event","plain","rubric","citation"):
            if d["raw"] != "accept" and d[k] is True:
                raise ValueError("Promotion by veto")
            if d["raw"] is None and d[k] is not None:
                raise ValueError("Retain generation failure")
        r.update({k:d[k] for k in ("raw","event","plain","rubric","citation")})
    def unique(exclude=None):
        return list({r["unit"]:r for r in pairs if r["family"]!=exclude}.values())
    rows=unique()
    contrasts={}
    for arm in ("rubric","plain","citation"):
        main=paired(rows,"event",arm,draws)
        sensitivity={f:paired(unique(f),"event",arm,0) for f in sorted({r["family"] for r in pairs})}
        for k,v in main.items():
            values=[t[k]["difference"] for t in sensitivity.values() if t[k]["difference"] is not None]
            v["leave_family_out"]=[min(values),max(values)] if values else None
        contrasts[arm]=main
    endpoints=defaultdict(list)
    for r in pairs:
        endpoints[r["patient"]].append(r)
    consistency={}
    for arm in ("event","plain","rubric","citation"):
        for changed in (True,False):
            eligible=[g for g in endpoints.values() if (len({r["ratings"]["route"]=="accept" for r in g})>1)==changed]
            hits=sum(all(r[arm] is (r["ratings"]["route"]=="accept") for r in g) for g in eligible)
            consistency[arm+("_changed" if changed else "_stable")]=[hits,len(eligible)]
    return dict(unique=len(rows),contrasts=contrasts,pairs=consistency)
