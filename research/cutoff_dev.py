"""Calibration uses four existing synthetic development charts only."""
import json, time
from research.language import charts
from research.cutoff import *
from research.wording import ROOT as BASE, ledger, write_new, read, request, MODEL, auth, batch_http, _http

ROOT=BASE.parent/"cutoff_dev"


def stimuli():
    for key,t in charts():
        if key not in ("TEXT-1a","TEXT-2a","TEXT-4b","TEXT-5b"):
            continue
        if key=="TEXT-4b":
            t["cutoff"]=t["sources"][-1]["occurred"]
        view=eligible(t)
        history,ids=retrospective(t,view)
        seen=[ids[s["id"]] for s in view["sources"]]
        yield key,history,fixed([ids[k] for k in ("r","a","x")]),seen


def jobs():
    for key,h,p,s in stimuli():
        for effort,n in (("low",512),("low",1024),("high",1024)):
            yield dict(custom_id=f"{key}-{effort}-{n}",params=verifier(h,p,s,"rubric",effort,n))


def local():
    for job in jobs():
        p=job["params"]
        if p["output_config"]["effort"]!="low":
            continue
        path=ROOT/(job["custom_id"]+".json")
        payload=dict(model=MODEL,prompt=p["messages"][0]["content"],system=p["system"],
                     format=ANSWER,stream=False,options=dict(num_ctx=8192,temperature=0,seed=42,num_predict=p["max_tokens"]))
        if path.exists():
            if read(path)["body"]!=payload:
                raise ValueError("Request drift")
            continue
        start=time.monotonic()
        raw=request("generate",payload)
        write_new(path,dict(body=payload,raw=raw,seconds=time.monotonic()-start))


def batch():
    data=list(jobs())
    ticket=ROOT/"ticket.json"
    if (ROOT/"results.json").exists():
        return
    reserve=sum((7000+5*j["params"]["max_tokens"])/1e6 for j in data)
    if not ticket.exists() and (ledger()!=2.028431 or reserve>.136 or (ROOT/"reservation.json").exists()):
        raise RuntimeError("Ledger drift")
    auth(poll_only=True)
    if not ticket.exists():
        counts=[]
        for j in data:
            n=_http("anthropic",{k:v for k,v in j["params"].items() if k!="max_tokens"},count=True)["input_tokens"]
            if not 0<n<=6000:
                raise RuntimeError("Count")
            counts.append(n)
        write_new(ROOT/"reservation.json",dict(requests=data,usd=reserve,counts=counts))
        write_new(ticket,json.loads(batch_http(payload=dict(requests=data))))
    path="/"+read(ticket)["id"]
    while True:
        status=json.loads(batch_http(path))
        if status["processing_status"]=="ended":
            if not (ROOT/"end.json").exists():
                write_new(ROOT/"end.json",status)
            write_new(ROOT/"results.json",[json.loads(line) for line in batch_http(path+"/results").splitlines()])
            return
        time.sleep(20)


if __name__=="__main__":
    import sys
    {"local":local,"batch":batch}[sys.argv[1]]()
