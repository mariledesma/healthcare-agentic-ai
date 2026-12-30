"""Offline paired audit. Replay identical saved plans and revisions, never call providers."""
from research.gap_trial import ROOT, BOOK, roster, read, summary, examples, recover, gate, independent
from research.gap_recovery import proof
from research.short_statistics import contrasts
from research.short_v2 import packet
import json
from collections import Counter
import secrets

ARMS=("B1","B2","raw","B4","B5","B6","B6_gated","reconstruct","ungated","recovery")


def rows(provider):
    refs={r["key"]:r["reference"] for r in examples()}
    refs.update(clear=dict(action="accept",label="supported",witness=["r","a","x"]),
                dispute=dict(action="human_review",label="conflicting",witness=["x","n"]))
    folder=ROOT/provider
    for key,task,archive in roster(provider):
        record=read(folder/(key+".json"))
        p=archive["proposal"]
        if p!=record["proposal"]:
            raise ValueError("Changed proposal")
        result=record["result"]
        def replay(step,prompt,data,schema):
            path=folder/(key+"-"+step)
            body=read(path.with_suffix(".input.json"))
            text=body["prompt"] if provider=="local" else body["messages"][0]["content"]
            if json.loads(text)!=data or prompt!=body["system"]:
                raise ValueError("Replay drift")
            raw=read(path.with_suffix(".reply.json"))["raw"]
            return json.loads(raw["response"] if provider=="local" else raw["content"][-1]["text"])
        if result["action"] and recover(task,p,replay)!=result:
            raise ValueError("Changed recovery")
        ref=refs[key]
        revision=result.get("revision",{})
        cited=set(revision.get("citations",[]))
        visible={s["id"] for s in task["sources"]}
        ids=set(p["citations"])
        review=record["review"]
        trace=result.get("trace",[])
        previous={s["id"] for step in archive.get("trace",[]) for s in step["records"]}
        retrieved={s["id"] for step in trace for s in step["records"]}
        yield dict(key=key,patient=task["patient"],family=task["patient"],permutation=0,
                   support=ref["label"],route=ref["action"],B1=independent(task),
                   B2=archive["direct"]["action"],raw=p["action"],
                   B4="clarify" if p["action"]=="accept" and not (ids and ids<=visible) else p["action"],
                   B5=gate(task,p),B6=review["action"],B6_gated=gate(task,review),
                   reconstruct=proof(task)["action"],ungated=revision.get("action"),recovery=result["action"],
                   tools=len(trace),additional=sorted(retrieved-previous) if previous else None,
                   cited=set(ref["witness"])<=cited<=visible,classified=revision.get("label")==ref["label"])


def metrics(group):
    report={}
    for arm in ARMS:
        report[arm]=dict(exact=sum(r[arm]==r["route"] for r in group),
                         retained=sum(r[arm]==r["route"]=="accept" for r in group),
                         unsafe=sum(r[arm]=="accept" and r["support"]!="supported" for r in group),
                         review=sum(r[arm]=="human_review" for r in group))
    return dict(n=len(group),eligible=sum(r["route"]=="accept" for r in group),
                unsupported=sum(r["support"]!="supported" for r in group),arms=report,
                recovered=[r["key"] for r in group if r["B5"]!="accept" and r["route"]==r["recovery"]=="accept"],
                incorrect_recovery=[r["key"] for r in group if r["B5"]!="accept" and
                                    r["support"]!="supported" and r["recovery"]=="accept"],
                tools=sum(r["tools"] for r in group),witness=sum(r["cited"] for r in group),
                classification=sum(r["classified"] for r in group),
                differences={a:contrasts(group,"recovery",a) for a in ("B5","B6")})


def study(provider):
    data=list(rows(provider))
    calls=[read(p) for p in (ROOT/provider).glob("*.reply.json")]
    tokens=Counter()
    for call in calls:
        r=call["raw"]
        if "usage" in r:
            u=r["usage"]
            tokens.update(input=u["input_tokens"],output=u["output_tokens"],
                          thinking=u["output_tokens_details"]["thinking_tokens"],
                          cache=u["cache_creation_input_tokens"]+u["cache_read_input_tokens"])
        else:
            tokens.update(input=r["prompt_eval_count"],output=r["eval_count"])
    return dict(rows=data,all=metrics(data),matched=metrics(data[:6]),calls=len(calls),
                seconds=sum(c["seconds"] for c in calls),tokens=dict(tokens))


def review(folder):
    items=[]
    for provider in ("sonnet","local"):
        for key,task,r in roster(provider):
            result=read(ROOT/provider/(key+".json"))["result"]
            if result.get("trace"):
                items.append(dict(key=provider+key,task=task,proposal=result["revision"]))
    from research.review_kit import create
    create(folder,"proposal",items)


if __name__=="__main__":
    print(json.dumps({p:study(p) for p in ("local","sonnet")},indent=2))
