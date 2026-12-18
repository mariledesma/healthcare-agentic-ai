"""One append-only book for both Phase 4e arms. Preview by default."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import pwd
import subprocess

from llm.pilot_transport import PilotClient, _http
from llm.sonnet_budget import RESERVE, SCALE, load, totals, submit, Stop, charge
from research.phase4e_design import (ROOT, DESIGN, checksum, design, roster, preflight, extension,
                                     PROTOCOL, read, digest)
from research.pilot_d import collect_one, load_record
from research.score_d import validate_record
from research.phase4c_replay import replay

LOCKED = "bd1c47a6bae9b3738e90c3118e0e65396261c59243f4ce1f018007a1e62a2bcd"
LIMIT = 37_000_000


def plan():
    if checksum(DESIGN)!=LOCKED or read(DESIGN)!=design():
        raise ValueError("Unapproved commercial requests")
    rows=preflight()+extension()
    return rows,list(roster(rows))


def allowance():
    previous=0
    for name,expected in (("pilot_c",50),("pilot_d",20)):
        with (ROOT.parent/name/"sonnet_spend.jsonl").open() as stream:
            spent,pending,completed,attempts=totals(load(stream))
        if pending or len(completed)!=expected or sum(attempts.values())!=expected:
            raise Stop("Previous expenses unresolved")
        previous+=spent
    if previous!=3053940:
        raise Stop("Account history changed")
    return min(LIMIT,4*SCALE-previous)


def budget(spent, remaining):
    if spent<0 or remaining<0 or spent+remaining*RESERVE>allowance():
        raise Stop("Unfunded request set")


def checked(root,tasks):
    # Pilot D has a separate $0.40 hard stop. Reconcile this book under its own limit.
    book=root/"sonnet_spend.jsonl"
    entries=[]
    if book.exists():
        with book.open() as f:
            entries=load(f)
    cost,pending,completed,attempts=totals(entries)
    n=len(completed)
    if (pending or n>len(tasks) or len(entries)!=2*n or len(attempts)!=n or
            any(e.get("stop") or e["kind"]=="error" for e in entries)):
        raise ValueError("Resolve outstanding or stopped collection")
    expected={"claude":set(),"sonnet_responses":set(),"slots":set()}
    client=PilotClient(read(PROTOCOL),"claude",tasks,root/"slots",None)
    for i,(key,args) in enumerate(tasks[:n]):
        hold,receipt=entries[2*i:2*i+2]
        sha=digest(client.request(*args))
        for e,kind in ((hold,"reserve"),(receipt,"reply")):
            if (e["kind"],e["task"],e["request"],e["attempt"])!=(kind,key,sha,1):
                raise Stop("Ledger request mismatch")
        rec=load_record(root/"claude"/(key+".json"),key,args)
        parsed=validate_record(rec,args,"claude")
        raw=read(root/"sonnet_responses"/(key+"-1.json"))
        call=rec["call"]
        usage=raw["usage"]
        slot=root/"slots"/(sha+"-0.json")
        if (digest(raw)!=receipt["response_sha256"] or receipt["usage"]!=usage
                or charge(usage)!=receipt["cost"] or receipt["cost"]>RESERVE
                or read(slot)!=dict(request_sha256=sha,attempt=1)
                or read(slot.with_suffix(".usage.json"))!={k:usage[k] for k in ("input_tokens","output_tokens")}
                or sha!=call["request_sha256"] or call["options"]!=read(DESIGN)["model"]
                or raw["model"]!=call["model"] or hold["counted_input"]!=call["counted_input_tokens"]
                or any(usage[k]!=call[k] for k in ("input_tokens","output_tokens"))):
            raise Stop("Receipt, identity or usage mismatch")
        if parsed is not None and (raw["stop_reason"]!="end_turn" or
                [x["text"] for x in raw["content"] if x["type"]=="text"]!=[call["raw_response"]]
                or json.loads(call["raw_response"])!=parsed):
            raise Stop("Content mismatch")
        expected["claude"].add(key+".json")
        expected["sonnet_responses"].add(key+"-1.json")
        expected["slots"].update((slot.name,slot.with_suffix(".usage.json").name))
    for folder,names in expected.items():
        if names!={p.name for p in (root/folder).glob("*.json")}:
            raise Stop("Missing or unexplained collection artifact")
    budget(cost,len(tasks)-n)
    return n,cost


def collect(root,transport,limit=None):
    rows,tasks=plan()
    if transport is _http and (root.resolve()!=Path(__file__).resolve().parents[1]/ROOT
                               or os.getenv("PHASE4E")!="sonnet-370"):
        raise Stop("Unapproved collection")
    root.mkdir(exist_ok=True,parents=True)
    cfg=dict(read(PROTOCOL),study="phase4e",max_usd=3.70)

    def send(provider,body,*,count=False):
        if count:
            return transport(provider,body,count=True)
        if digest(body)!=digest(client.request(*args)) or provider!="anthropic":
            raise Stop("Request mismatch")
        budget(spent,1)
        return submit(body,key,client.last_call["counted_input_tokens"],transport,
                      book=root/"sonnet_spend.jsonl")

    with (root/"collection.lock").open("a") as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        n,spent=checked(root,tasks)
        client=PilotClient(cfg,"claude",tasks,root/"slots",send)
        for i,(key,args) in enumerate(tasks[n:limit],n):
            if i and read(root/"claude"/(tasks[0][0]+".json"))["status"]!="valid":
                raise Stop("Invalid first response")
            collect_one(client,key,args,root/"claude")
            size,spent=checked(root,tasks)
            if size!=i+1:
                raise Stop("Receipt missing")
            rec=load_record(root/"claude"/(key+".json"),key,args)
            if rec["status"]!="valid":
                raise Stop("Inspect saved failed generation")
            result=replay(rows[i//2],rec)
            if result["arms"]["after"]["execution_performed"] or not result["generated"]:
                raise Stop("Governance validation")
            print("verified",size,"cumulative USD",spent/SCALE,flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    opt=parser.parse_args()
    _,tasks=plan()
    n,spent=checked(ROOT,tasks)
    print("Completed",n,"accounted",spent/SCALE,"remaining maximum",(len(tasks)-n)*RESERVE/SCALE,flush=True)
    if not opt.live or n==len(tasks):
        return
    if os.getenv("PHASE4E")!="sonnet-370" or ROOT.resolve()!=Path(__file__).resolve().parents[1]/ROOT:
        raise SystemExit("Wrong checkout or authorization")
    os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
    if not os.environ.get("ANTHROPIC_API_KEY"):
        secret=subprocess.run(["/usr/bin/security","find-generic-password","-a",pwd.getpwuid(os.getuid()).pw_name,
                               "-s","radiology-pilot-c","-w"],capture_output=True)
        if secret.returncode or not secret.stdout.strip().startswith(b"sk-ant-"):
            raise SystemExit("Keychain unavailable")
        os.environ["ANTHROPIC_API_KEY"]=secret.stdout.strip().decode("ascii")
        del secret
    try:
        collect(ROOT,_http)
    except Exception as exc:
        raise SystemExit("Stopped: "+type(exc).__name__+". Check receipts before proceeding.") from None
    finally:
        os.environ.pop("ANTHROPIC_API_KEY",None)


if __name__=="__main__":
    main()
