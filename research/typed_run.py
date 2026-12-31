"""Only generated TEXT cases. Serial staged calls plus one independent extraction batch."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from llm.pilot_transport import NoRedirect
from research.language import charts, EXTRACT, SCHEMA
from research.short_agent import MODEL, request, write_new, submit, summary, _http, SCALE, RESERVE

ROOT = Path("results/radiology/typed")
BOOK = ROOT / "sonnet_spend.jsonl"
BATCH = ROOT / "batch"
URL = "https://api.anthropic.com/v1/messages/batches"
LIMIT = .75


def read(path):
    return json.loads(path.read_text())


def check():
    prior = [summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl") if p != BOOK]
    current = summary(BOOK) if BOOK.exists() else {}
    # Hold ten full standard reservations even after batch settlement.
    if ((ROOT/"veto"/"reservation.json").exists() or any(p["pending"] for p in prior) or current.get("pending") or
            abs(sum(p["accounted_usd"] for p in prior)-1.690814)>1e-7 or
            current.get("accounted_usd",0)+11*RESERVE/SCALE > LIMIT):
        raise RuntimeError("Check spending and outstanding calls")


def auth(poll_only=False):
    if not poll_only:
        check()
    os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
    token=subprocess.run(["/usr/bin/security","find-generic-password","-a",os.environ["USER"],
                          "-s","radiology-pilot-c","-w"],capture_output=True,timeout=180,check=True)
    os.environ["ANTHROPIC_API_KEY"]=token.stdout.strip().decode()


def body(prompt,data,schema):
    return dict(model="claude-sonnet-5-5",system=prompt,max_tokens=512,
                messages=[dict(role="user",content=json.dumps(data,sort_keys=True))],
                thinking=dict(type="between_tools"),
                output_config=dict(effort="low",format=dict(type="json_schema",schema=schema)))


def batch_http(path="",payload=None):
    req=Request(URL+path, data=json.dumps(payload).encode() if payload else None,
                headers={"x-api-key":os.environ["ANTHROPIC_API_KEY"],"anthropic-version":"2023-06-01",
                         "Content-Type":"application/json"})
    with build_opener(NoRedirect(),ProxyHandler({})).open(req,timeout=120) as r:
        return r.read(2_000_000)


def batch():
    BATCH.mkdir(parents=True,exist_ok=True)
    ticket=BATCH/"ticket.json"
    if not ticket.exists():
        if (BATCH/"reservation.json").exists():
            raise RuntimeError("Unresolved batch reservation")
        jobs=[dict(custom_id=k,params=body(EXTRACT,t,SCHEMA)) for k,t in charts()]
        for job in jobs:
            n=_http("anthropic",{k:v for k,v in job["params"].items() if k!="max_tokens"},count=True)
            if not 0<n["input_tokens"]<=6000:
                raise RuntimeError("Token cap")
        write_new(BATCH/"reservation.json",dict(requests=jobs,usd=len(jobs)*RESERVE/SCALE))
        write_new(ticket,json.loads(batch_http(payload=dict(requests=jobs))))
    path="/"+read(ticket)["id"]
    while not (BATCH/"results.json").exists():
        status=json.loads(batch_http(path))
        if status["processing_status"]=="ended":
            write_new(BATCH/"end.json",status)
            write_new(BATCH/"results.json",[json.loads(line) for line in batch_http(path+"/results").splitlines()])
            break
        time.sleep(30)


def local():
    folder=ROOT/"local"
    folder.mkdir(parents=True,exist_ok=True)
    for k,t in charts():
        path=folder/(k+".json")
        if path.exists():
            continue
        data=dict(model=MODEL,system=EXTRACT,prompt=json.dumps(t,sort_keys=True),format=SCHEMA,
                  options=dict(seed=42,temperature=0,num_ctx=8192,num_predict=768),stream=False)
        start=time.monotonic()
        reply=request("generate",data)
        write_new(path,dict(body=data,raw=reply,seconds=time.monotonic()-start))
        print(k,reply["done_reason"],flush=True)


if __name__=="__main__":
    mode,=sys.argv[1:]
    if mode=="local":
        local()
    elif mode=="batch":
        auth()
        batch()


def staged(replay=True, diagnostic=False):
    from research.typed import episode
    folder = ROOT / "sonnet"
    if not replay:
        folder.mkdir(parents=True,exist_ok=True)
    cache = {}
    if diagnostic:
        for saved in sorted(folder.glob("TEXT-*.input.json")):
            source = saved.name.split(".")[0]
            if (folder/(source+".reply.json")).exists():
                cache.setdefault(json.dumps(read(saved),sort_keys=True),source)
    def store(path, value):
        if path.exists() or replay:
            if read(path) != value:
                raise RuntimeError("Request or replay drift")
        else:
            write_new(path,value)

    def ask(stage,prompt,data,schema):
        name = ("probe-" if diagnostic else "")+key+"-"+stage
        params = body(prompt,data,schema)
        store(folder/(name+".input.json"), params)
        signature = json.dumps(params,sort_keys=True)
        if signature in cache:
            store(folder/(name+".reuse.json"),dict(source=cache[signature]))
        source = cache.setdefault(signature,name)
        path = folder/(source+".reply.json")
        if not path.exists() and not replay:
            check()
            start=time.monotonic()
            count=_http("anthropic",{k:v for k,v in params.items() if k!="max_tokens"},count=True)
            raw=submit(params,name,count["input_tokens"],_http,BOOK)
            write_new(path,dict(raw=raw,seconds=time.monotonic()-start))
        raw=read(path)["raw"]
        if raw["stop_reason"]!="end_turn":
            raise ValueError("truncated")
        result=json.loads(raw["content"][-1]["text"])
        if set(result)!=set(schema["properties"]):
            raise ValueError("schema")
        return result

    for key, task in charts():
        try:
            if diagnostic and key not in ("TEXT-1a","TEXT-2a","TEXT-3b","TEXT-5a"):
                continue
            result=episode(task,ask,diagnostic=diagnostic)
        except ValueError as exc:
            result=dict(error=str(exc))
        store(folder/(("probe-" if diagnostic else "")+key+".json"),result)
        if not replay:
            print(key,flush=True)
        yield key,task,result
