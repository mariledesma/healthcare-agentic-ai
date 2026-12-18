"""Serial Phase 4f narrative pilot. Uses the prior verified store and receipt contracts."""
import argparse
import fcntl
import os
from pathlib import Path
import pwd
import subprocess

from llm.pilot_transport import PilotClient, _http
from llm.sonnet_budget import RESERVE, SCALE, load, totals, submit, Stop
from research.phase4e_collect import checked
from research.phase4f_design import ROOT, LOCK, checksum, read, PROTOCOL, manifest, tasks, digest
from research.phase4f_proof import decision
from research.pilot_d import collect_one, load_record

SHA="75594a1fd49ea77ea4a3b5745a6a63ae8be11374b0485c889ade1a73100fa25c"


def locked():
    if checksum(LOCK)!=SHA or manifest()!=read(LOCK):
        raise Stop("Unapproved task or source change")
    return list(tasks(read(LOCK)["rows"]))


def bound(cost,remaining):
    previous=0
    for name in ("pilot_c","pilot_d","phase4e"):
        with (ROOT.parent/name/"sonnet_spend.jsonl").open() as f:
            spent,pending,_,_=totals(load(f))
        if pending:
            raise Stop("Unsettled reservations")
        previous+=spent
    if (previous!=5998240 or cost<0 or remaining<0 or
            cost+remaining*RESERVE>min(15_000_000,4*SCALE-previous)):
        raise Stop("Budget or prior receipt drift")


def verify(root,roster):
    n,cost=checked(root,roster)
    bound(cost,len(roster)-n)
    return n,cost


def collect(root,transport,limit=None):
    roster=locked()
    if transport is _http and (root.resolve()!=Path(__file__).resolve().parents[1]/ROOT
                               or os.getenv("PHASE4F")!="serial-150"):
        raise Stop("Unauthorized transport")
    root.mkdir(exist_ok=True,parents=True)
    def sender(provider,body,*,count=False):
        if count:
            return transport(provider,body,count=True)
        if digest(body)!=digest(client.request(*args)) or provider!="anthropic":
            raise Stop("Request drift")
        bound(spent,len(roster)-i)
        return submit(body,key,client.last_call["counted_input_tokens"],transport,book=root/"sonnet_spend.jsonl")

    with (root/"collection.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        n,spent=verify(root,roster)
        client=PilotClient(dict(read(PROTOCOL),study="phase4f",max_usd=1.50),"claude",roster,root/"slots",sender)
        for i,(key,args) in enumerate(roster[n:limit],n):
            if i and read(root/"claude"/(roster[0][0]+".json"))["status"]!="valid":
                raise Stop("Invalid first receipt")
            collect_one(client,key,args,root/"claude")
            size,spent=verify(root,roster)
            if size!=i+1:
                raise Stop("Incomplete receipt")
            record=load_record(root/"claude"/(key+".json"),key,args)
            if i==0 and record["output"] is None:
                raise Stop("Inspect first attempt")
            if key.endswith("B3") and record["output"]:
                if decision(args[1],record["output"]["events"])["executed"]:
                    raise Stop("Execution forbidden")
            print(size,spent/SCALE,flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    opt=parser.parse_args()
    roster=locked()
    n,cost=verify(ROOT,roster)
    print("Verified",n,"USD",cost/SCALE,"remaining maximum",(len(roster)-n)*RESERVE/SCALE,flush=True)
    if not opt.live or n==len(roster):
        return
    if os.getenv("PHASE4F")!="serial-150" or ROOT.resolve()!=Path(__file__).resolve().parents[1]/ROOT:
        raise SystemExit("Unapproved location or session")
    os.environ["SSL_CERT_FILE"]="/etc/ssl/cert.pem"
    if not os.environ.get("ANTHROPIC_API_KEY"):
        key=subprocess.run(["/usr/bin/security","find-generic-password","-a",pwd.getpwuid(os.getuid()).pw_name,
                            "-s","radiology-pilot-c","-w"],capture_output=True)
        if key.returncode or not key.stdout.strip().startswith(b"sk-ant-"):
            raise SystemExit("Keychain unavailable")
        os.environ["ANTHROPIC_API_KEY"]=key.stdout.strip().decode("ascii")
        del key
    try:
        collect(ROOT,_http)
    except Exception as exc:
        raise SystemExit("Stopped: "+type(exc).__name__+". Reconcile before proceeding.") from None
    finally:
        os.environ.pop("ANTHROPIC_API_KEY",None)


if __name__=="__main__":
    main()
