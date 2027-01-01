"""Primary transport. No generation on import or preflight. No arbitrary data inputs."""
import json
from pathlib import Path
from llm.sonnet_budget import Stop
from research.primary_ready import locked_inputs, expand
from research.solo_reference import WORK, identity, checked, validate
from research.solo_agent import episode, PLAN, FINAL
from research.typed import PROMPTS
from research.short_parity import independent, eligible
from research.short_agent import ANSWER, write_new, _http, submit, RESERVE, SCALE, summary
from research.typed_run import auth, body, read
from research.wording import ledger
from research.provenance import digest

ROOT=Path("results/radiology/solo_v2")
BOOK=ROOT/"sonnet_spend.jsonl"
LOCK=WORK/"protocol.lock.json"
CONFIG=dict(model="claude-sonnet-5-5",ceiling=1.90,reads=4,output=512,version="2.1",
            standard_usd_per_million=[2,10],effort="low",thinking="between_tools",retry=0)


def masked(task):
    view=eligible(task)
    codes={s["id"]:"doc-"+digest([view["patient"],s["id"]])[:10] for s in view["sources"]}
    if len(set(codes.values()))!=len(codes):
        raise ValueError("Collision")
    sources=[]
    for s in view["sources"]:
        row=dict(s,id=codes[s["id"]])
        for k in ("link","replaces"):
            if k in row:
                row[k]=codes.get(row[k],"unavailable")
        sources.append(row)
    return dict(view,sources=sources),codes


def candidate():
    return dict(files=locked_inputs(),reference=identity(),configuration=CONFIG,
                prompts=digest([PLAN,FINAL,PROMPTS,ANSWER]),
                directory=digest([masked(s["task"])[0] for s in checked()]))


def prerequisites():
    reference=read(WORK/"reference.lock.json")
    labels=validate(read(WORK/"author-audit.json"))
    if (reference["identity"]!=identity() or reference["labels"]!=labels
        or digest(labels)!=reference["hash"]):
        raise ValueError("Author reference drift")
    expand(labels)
    declaration=read(WORK/"provenance.json")
    if (declaration.get("personally_audited") is not True or
        declaration.get("confirmed_no_primary_tuning") is not True or
        not declaration.get("prior_exposure","").strip()):
        raise ValueError("Unresolved provenance")
    return dict(candidate(),labels=reference["hash"],attestation=digest(declaration))


def lock():
    if ROOT.exists():
        raise RuntimeError("Existing primary archive")
    record=prerequisites()
    if read(Path("evaluation/solo/primary_candidate.json"))!=candidate():
        raise RuntimeError("Reconcile protocol changes before locking")
    write_new(LOCK,record)


def guard():
    if (not LOCK.exists() or read(LOCK)!=prerequisites() or
            read(Path("evaluation/solo/primary_candidate.json"))!=candidate()):
        raise RuntimeError("Missing or changed protocol lock")


def parse(raw,schema):
    if raw.get("stop_reason")!="end_turn":
        raise ValueError("truncated")
    try:
        result=json.loads(raw["content"][-1]["text"])
        if not isinstance(result,dict) or set(result)!=set(schema["properties"]):
            raise ValueError
        for k,s in schema["properties"].items():
            v=result[k]
            if s["type"]=="array":
                if not isinstance(v,list) or any(not isinstance(x,str) or x not in s["items"].get("enum",[x]) for x in v):
                    raise ValueError
            elif not isinstance(v,str) or not v.strip() or v not in s.get("enum",[v]):
                raise ValueError
    except (KeyError,IndexError,TypeError,ValueError):
        raise ValueError("malformed") from None
    return result


def trial(task,invoke):
    view,mapping=masked(task)
    errors={}
    observed=[]
    def ask(step,prompt,data,schema):
        if step.startswith("read") or step=="proposal":
            observed.extend(data.get("observations",data.get("sources",[]))[len(observed):])
        raw=invoke(step,body(prompt,data,schema))
        try:
            return parse(raw,schema)
        except ValueError as exc:
            errors[step]=str(exc)
            if step in PROMPTS:
                return dict(action=None,label=None)
            raise
    try:
        r=episode(view,ask)
    except ValueError as exc:
        return dict(observed=observed,errors=errors or {"agent":str(exc)},executed=False,advisory_release=False,
                    comparisons=dict(tracker=independent(view),raw=None,event=None,citation=None,plain=None,rubric=None))
    for failed in errors:
        r["comparisons"][failed]=None
    return dict(r,errors=errors,mapping=mapping)


def collect(live=False):
    guard()
    if live:
        if ledger()+RESERVE/SCALE>4:
            raise Stop("Insufficient balance above reserve")
        auth(poll_only=True)
    def save(path,data):
        if not live or path.exists():
            if read(path)!=data:
                raise RuntimeError("Replay drift")
        else:
            write_new(path,data)
    def invoke(step,params):
        name=unit["key"]+"-"+step
        save(ROOT/(name+".input.json"),params)
        rawpath=ROOT/"sonnet_responses"/(name+"-1.json")
        if not rawpath.exists() and live:
            spent=summary(BOOK)["accounted_usd"] if BOOK.exists() else 0
            if spent+RESERVE/SCALE>CONFIG["ceiling"] or ledger()+RESERVE/SCALE>4:
                raise RuntimeError("Stop before next reservation")
            n=_http("anthropic",{k:v for k,v in params.items() if k!="max_tokens"},count=True)
            if BOOK.exists() and any(json.loads(line)["task"]==name for line in BOOK.read_text().splitlines()):
                raise Stop("Prior attempt without replayable response")
            submit(params,name,n["input_tokens"],_http,BOOK)
        raw=read(rawpath)
        receipts=[json.loads(line) for line in BOOK.read_text().splitlines()]
        if not any(x["kind"]=="reply" and not x["stop"] and x["request"]==digest(params)
                   and x["response_sha256"]==digest(raw) and x["task"]==name for x in receipts):
            raise RuntimeError("Missing verified receipt")
        return raw
    for unit in checked():
        row=trial(unit["task"],invoke)
        save(ROOT/(unit["key"]+".json"),row)
        yield unit["key"],row


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["lock"]:
        lock()
    elif sys.argv[1:]==["collect-approved"]:
        list(collect(True))
    elif sys.argv[1:]==["replay"]:
        list(collect())
    else:
        print(json.dumps(candidate(),indent=2))
