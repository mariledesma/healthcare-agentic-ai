"""Prospective acquisition experiment. Only simulated advisory claims. No inference on import."""
from pathlib import Path
import json
from hashlib import sha256
from research import solo_run as previous
from research.solo_reference import WORK, checked
from research.primary_ready import expand
from research.primary_audit import inventory, build
from research.primary_stats import paired
from research.cutoff import (histories, monitor, verifier, fixed, votes, eligible, masked, parse,
                             ANSWER, digest)
from research.short_parity import independent
from research.solo_agent import PLAN, FINAL
from research.short_agent import write_new, RESERVE, SCALE, summary, submit, _http
from research.typed_run import read, body, auth
from research.wording import ledger

ROOT=Path("results/radiology/acquisition_v3")
BOOK=ROOT/"sonnet_spend.jsonl"
CANDIDATE=Path("evaluation/solo/acquisition_v3.json")
LOCK=WORK/"acquisition_v3.lock.json"
CONFIG=dict(previous.CONFIG,version="3.0",high_effort="high",ceiling=1.90)
ARMS=("event","metadata","existence","plain_full","rubric_full","plain_filtered",
      "rubric_filtered","rubric_high")
FAMILIES=("availability","booking","finding","replacement")
NOTES=WORK/"explanations_v3.json"


def challenges():
    # No reference labels. Same source keys in each member of the matched set.
    _,info=inventory()
    selected={}
    for row in build():
        if not row["permutation"] and row["family"] in FAMILIES:
            key=info["links"][row["key"]]
            selected.setdefault(key,[]).append(row["key"])
    return selected


def candidate():
    h=histories()
    extra=["research/acquisition_v3.py","research/cutoff.py","docs/acquisition_v3.md",
           "research/solo_audit.html"]
    return dict(previous.candidate(),configuration=CONFIG,full=digest(h),design=challenges(),
                extra={k:sha256(Path(k).read_bytes()).hexdigest() for k in extra},
                changed=sum(eligible(t)!=t for t,_ in h.values()))


def requirements():
    if candidate()!=read(CANDIDATE) or previous.LOCK.exists() or previous.ROOT.exists():
        raise RuntimeError("Protocol drift or prior collection")
    record=previous.prerequisites()
    return dict(candidate=digest(candidate()),labels=record["labels"],attestation=record["attestation"])


def guard():
    if not LOCK.exists() or read(LOCK)!=requirements():
        raise RuntimeError("Author and version locks required")


def adjudicate(h,p,seen,invoke):
    result=monitor(h,p,seen,invoke)
    if p["action"]=="accept":
        raw=invoke("rubric_high",verifier(h,p,seen,"rubric","high"))
        try:
            answer=parse(raw,ANSWER)
            record=dict(reply=answer,**votes(h,p,seen,answer))
        except ValueError as e:
            record=dict(error=str(e),release=None,opinion=None)
        result["reviews"]["rubric_high"]=record
        result["rubric_high"]=record["release"]
        result["rubric_high_opinion"]=record["opinion"]
    else:
        result["rubric_high"]=result["rubric_high_opinion"]=False
    return result


from copy import deepcopy
from research.short_agent import obj,string


def episode(task, ask):
    view=eligible(task)
    remaining={s["id"]:s for s in view["sources"]}
    context={k:v for k,v in view.items() if k!="sources"}
    seen=[]
    trace=[]
    stop="limit"
    for i in range(4):
        if not remaining:
            stop="exhausted"
            break
        directory=[{k:s[k] for k in ("id","exam","cycle","recorded")} for s in remaining.values()]
        schema=obj(dict(read=dict(type="array",items=string(list(remaining))),gap=string()))
        plan=ask(f"read{i}",PLAN+" Return an empty list to finish after at least one read.",
                 dict(context,directory=directory,observations=deepcopy(seen)),schema)
        ids=plan["read"]
        if len(ids)!=len(set(ids)) or not set(ids)<=remaining.keys() or (not ids and not seen):
            raise ValueError("Unavailable or duplicate document, or empty first action")
        records=[remaining.pop(uid) for uid in ids]
        trace.append(dict(plan=plan,records=records))
        if not ids:
            stop="finish"
            break
        seen.extend(records)
    if not remaining:
        stop="exhausted"
    proposal=ask("proposal",FINAL,dict(context,sources=seen),ANSWER)
    return dict(trace=trace,stop=stop,proposal=proposal,executed=False)


def investigate(h,invoke):
    # Use original controller through its existing proposal boundary. Never run old veto calls.

    view=eligible(h)
    trace=[]
    def ask(step,prompt,data,schema):
        if step not in ("proposal","read0","read1","read2","read3"):
            raise RuntimeError("Unexpected generation")
        raw=invoke(step,body(prompt,data,schema))
        result=parse(raw,schema)
        trace.append(dict(step=step,answer=result))
        return result
    try:
        row=episode(view,ask)
    except ValueError as exc:
        return dict(error=str(exc),trace=trace,executed=False,advisory_release=False,
                    comparisons=dict(raw=None,tracker=independent(view),**{a:None for a in ARMS}))
    seen=[s["id"] for step in row["trace"] for s in step["records"]]
    p=row["proposal"]
    scores=adjudicate(h,p,seen,invoke)
    return dict(row,observed=seen,advisory_release=scores["event"],
                comparisons=dict(scores,raw=p["action"],tracker=independent(view)))


def transport(live):
    guard()
    if live:
        if ledger()+RESERVE/SCALE>4:
            raise RuntimeError("Reserve")
        auth(poll_only=True)
    def save(path,data):
        if live and not path.exists():
            write_new(path,data)
        elif read(path)!=data:
            raise RuntimeError("Archive drift")
    def invoke(step,params):
        name=digest(params)
        save(ROOT/(name+".input.json"),params)
        path=ROOT/"sonnet_responses"/(name+"-1.json")
        if live and not path.exists():
            spent=summary(BOOK)["accounted_usd"] if BOOK.exists() else 0
            if spent+RESERVE/SCALE>CONFIG["ceiling"] or ledger()+RESERVE/SCALE>4:
                raise RuntimeError("Stop before reservation")
            if BOOK.exists() and any(json.loads(line)["task"]==name for line in BOOK.read_text().splitlines()):
                raise RuntimeError("Prior attempt unavailable")
            n=_http("anthropic",{k:v for k,v in params.items() if k!="max_tokens"},count=True)
            submit(params,name,n["input_tokens"],_http,BOOK)
        raw=read(path)
        if not any(r["kind"]=="reply" and not r["stop"] and r["request"]==name
                   and r["response_sha256"]==digest(raw) for r in map(json.loads,BOOK.read_text().splitlines())):
            raise RuntimeError("Receipt drift")
        return raw
    return save,invoke


def collect(live=False):
    save,invoke=transport(live)
    selected=challenges()
    cases=histories()
    rows={}
    for arm,keys in (("natural",cases),("fixed",selected)):
        rows[arm]={}
        for key in keys:
            h,ids=cases[key]
            calls={}
            def request(step,params):
                calls[step]=digest(params)
                return invoke(step,params)
            if arm=="natural":
                row=investigate(h,request)
            else:
                p=fixed([ids[i] for i in ("r","a","x")])
                seen=[s["id"] for s in eligible(h)["sources"]]
                row=dict(proposal=p,observed=seen,executed=False,
                         comparisons=dict(adjudicate(h,p,seen,request),raw="accept"))
            row["calls"]=calls
            save(ROOT/(arm+"-"+key+".json"),row)
            rows[arm][key]=row
    return rows


def packet(rows):
    return {k:dict(case=eligible(h),proposal=rows["natural"][k].get("proposal"),
                   validity="",citations="",basis="",decisive=[]) for k,(h,_) in histories().items()}


def contrasts(labels,rows,subset=False):
    roster=expand(labels)
    units={r["unit"]:r for r in roster}
    selected=set(challenges()) if subset else set(labels)
    if set(rows)!=selected:
        raise ValueError("Incomplete experiment")
    data=[]
    for key,row in rows.items():
        scores=row["comparisons"]
        obs=dict(units[key],**scores)
        for name in ARMS[3:]:
            obs.setdefault(name+"_opinion",None)
        if obs["raw"]!="accept" and any(obs[k] for k in ARMS):
            raise ValueError("Veto promotion")
        data.append(obs)
    contrasts={}
    comparisons=[("event",k) for k in ARMS[1:]]
    comparisons.extend([("event","plain_full_opinion"),("event","rubric_full_opinion"),("metadata","existence"),
                        ("rubric_high","rubric_full"),("event","tracker_accept")])
    for r in data:
        r["agent_accept"]=None if r["raw"] is None else r["raw"]=="accept"
        r["tracker_accept"]=r.get("tracker")=="accept"
    if subset:
        comparisons.pop()
    else:
        comparisons.append(("event","agent_accept"))
    for a,b in comparisons:
        result=paired(data,a,b)
        families={r["family"] for r in roster}
        for f in families:
            keep={r["unit"] for r in roster if r["family"]!=f and
                  (not subset or r["family"] in FAMILIES)}
            drop=paired([r for r in data if r["unit"] in keep],a,b,0)
            for k,v in drop.items():
                result[k].setdefault("omit_family",{})[f]=v["difference"]
        contrasts[a+"-"+b]=result
    late={k for k,(h,_) in histories().items() if eligible(h)!=h}
    for style in ("plain","rubric"):
        for suffix in ("","_opinion"):
            contrasts[style+"_late"+suffix]=paired([r for r in data if r["unit"] in late],
                style+"_full"+suffix,style+"_filtered"+suffix)
    matched={}
    by_id={r["unit"]:r for r in data}
    for pair in roster:
        if subset and pair["family"] not in FAMILIES:
            continue
        matched.setdefault(pair["patient"],[]).append(by_id[pair["unit"]])
    consistency={}
    for arm in ARMS:
        for changed in (False,True):
            groups=[g for g in matched.values() if (len({r["ratings"]["support"]=="supported" for r in g})>1)==changed]
            hits=sum(all(r[arm] is (r["ratings"]["support"]=="supported") for r in g) for g in groups)
            consistency[arm+("_changed" if changed else "_stable")]=[hits,len(groups)]
    return dict(n=len(data),pairs=consistency,groups=len({r["cluster"] for r in data}),contrasts=contrasts)


def score():
    from research.solo_results import joint
    from collections import Counter
    guard()
    notes=read(NOTES)
    labels=read(WORK/"reference.lock.json")["labels"]
    rows=collect()
    for k,blank in packet(rows).items():
        n=notes[k]
        if n["proposal"]!=blank["proposal"] or n["case"]!=blank["case"]:
            raise ValueError("Packet drift")
        if n["proposal"] and (not n["basis"].strip() or
            n["citations"] not in ("sufficient","insufficient","unevaluable") or
            not set(n["decisive"])<={s["id"] for s in blank["case"]["sources"]}):
            raise ValueError("Finish citation coding")
    decisions={k:r["comparisons"] for k,r in rows["natural"].items()}
    out=dict(joint=joint(labels,decisions,notes),citations=Counter(n["citations"] for n in notes.values()))
    for name in ("raw","tracker"):
        out[name]=dict(exact=sum(d[name]==labels[k]["route"] for k,d in decisions.items()),
            n=len(decisions),failed=sum(d[name] is None for d in decisions.values()),
            review=sum(d[name]=="human_review" for d in decisions.values()),
            unnecessary=[sum(d[name]=="human_review" and labels[k]["route"]!="human_review"
                            for k,d in decisions.items()),sum(v["route"]!="human_review" for v in labels.values())])
    for name,block in rows.items():
        out[name]=contrasts(labels,block,name=="fixed")
    out["tools"]=dict(stops=Counter(r.get("stop","failed") for r in rows["natural"].values()),
        reads=sum(sum(bool(t.get("records")) for t in r["trace"]) for r in rows["natural"].values()),
        sources=sum(len(r.get("observed",[])) for r in rows["natural"].values()))
    out["failures"]={name:dict(agent=sum("error" in r for r in block.values()),
        review_slots=Counter(k for r in block.values() for k,v in r["comparisons"].get("reviews",{}).items()
                             if "error" in v)) for name,block in rows.items()}
    usage=Counter()
    for v in map(json.loads,BOOK.read_text().splitlines()):
        if v["kind"]=="reply":
            u=v["usage"]
            usage.update(calls=1,seconds=v["seconds"],usd=v["cost"]/SCALE,
                         input=u["input_tokens"],output=u["output_tokens"],
                         thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
                         cache=u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0))
    return dict(out,usage=usage)


if __name__=="__main__":
    import sys
    args=sys.argv[1:]
    if args==["lock"]:
        if ROOT.exists():
            raise RuntimeError("Existing archive")
        write_new(LOCK,requirements())
    elif args==["collect-approved"]:
        collect(True)
    elif args==["prepare"]:
        write_new(NOTES,packet(collect()))
    elif args==["score"]:
        print(json.dumps(score(),indent=2))
    else:
        print(json.dumps(candidate(),indent=2))
