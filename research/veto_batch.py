"""Primary veto transport rehearsal on previously saved synthetic approvals only."""
import json
import time
from llm.sonnet_budget import charge
from research.natural_run import collect
from research.typed import primary
from research.typed_run import ROOT, BOOK, BATCH, RESERVE, SCALE, auth, check, batch_http, body, read, write_new, _http, summary

FOLDER = ROOT/"veto"
ROUTES = ["accept","accept","accept","human_review","human_review","reject"]


def compare(replies=None):
    jobs=[]
    rows=[]
    for provider in ("sonnet","compact"):
        for i,(task,record) in enumerate(collect(provider)):
            key=provider+"-"+task["patient"]
            proposal=record["initial"]
            def ask(name,prompt,data,schema):
                uid=key+"-"+name
                jobs.append(dict(custom_id=uid,params=body(prompt,data,schema)))
                if replies is None:
                    return proposal
                reply=replies[uid]
                if reply["type"]!="succeeded" or reply["message"]["stop_reason"]!="end_turn":
                    raise RuntimeError("Failed verifier response")
                return json.loads(reply["message"]["content"][-1]["text"])
            rows.append(dict(key=key,route=ROUTES[i],**primary(task,proposal,ask)))
    return jobs,rows


def run():
    FOLDER.mkdir(exist_ok=True)
    ticket=FOLDER/"ticket.json"
    auth(poll_only=ticket.exists())
    if not ticket.exists():
        jobs,_=compare()
        if len(jobs)!=14 or not (BATCH/"results.json").exists():
            raise RuntimeError("Inventory mismatch")
        if summary(BOOK)["accounted_usd"]+24*RESERVE/SCALE > .75:
            raise RuntimeError("Cap")
        for job in jobs:
            n=_http("anthropic",{k:v for k,v in job["params"].items() if k!="max_tokens"},count=True)
            if not 0<n["input_tokens"]<=6000:
                raise RuntimeError("Token cap")
        write_new(FOLDER/"reservation.json",dict(requests=jobs,usd=len(jobs)*RESERVE/SCALE))
        write_new(ticket,json.loads(batch_http(payload=dict(requests=jobs))))
    path="/"+read(ticket)["id"]
    while not (FOLDER/"results.json").exists():
        status=json.loads(batch_http(path))
        if status["processing_status"]=="ended":
            if not (FOLDER/"end.json").exists():
                write_new(FOLDER/"end.json",status)
            write_new(FOLDER/"results.json",[json.loads(line) for line in batch_http(path+"/results").splitlines()])
            break
        time.sleep(30)


def audit():
    raw=read(FOLDER/"results.json")
    jobs,rows=compare({r["custom_id"]:r["result"] for r in raw})
    if jobs!=read(FOLDER/"reservation.json")["requests"] or len(raw)!=len(jobs):
        raise RuntimeError("Replay drift")
    usage=[r["result"]["message"]["usage"] for r in raw]
    return dict(rows=rows,usd=sum(map(charge,usage))/(2*SCALE),
                input=sum(r["input_tokens"] for r in usage), output=sum(r["output_tokens"] for r in usage))


if __name__=="__main__":
    run()
