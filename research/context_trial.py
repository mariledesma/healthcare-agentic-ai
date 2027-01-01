"""Synthetic development only. Interpret one indexed assertion, not a whole workflow."""
import json
import sys
import time
from pathlib import Path
from research.typed_run import auth, body, batch_http, read, write_new, _http, MODEL, request, summary
from research.short_agent import obj, string
from research.phase4f_proof import lexical
from llm.sonnet_budget import charge, SCALE, RESERVE
from research.provenance import digest

ROOT = Path("results/radiology/context_trial")
TEXT = [
    ("The requested images were acquired.", "yes"),
    ("The technologist obtained the requested series in its entirety.", "yes"),
    ("She left before any pictures could be taken.", "no"),
    ("It appears the scan might have gone ahead. Confirmation is lacking.", "unknown"),
    ("The interval study from last Thursday is on screen. Its sequences are diagnostic.", "yes"),
    ("The examination was completed per the calendar, but whether any images were obtained is unclear.", "unknown")
]
PROMPT = """Interpret imaging acquisition for the indexed finding in the selected source only.
Preserve source and finding IDs. Quote the complete selected line exactly including the finding prefix.
Return yes if imaging was obtained, no if explicitly denied, unknown for unresolved uncertainty.
A booking alone is insufficient. Do not transfer assertions from other records."""
SCHEMA = obj(dict(id=string(),finding=string(),quote=string(),assertion=string(["yes","no","unknown"])))


def cases():
    for i,(line,_) in enumerate(TEXT):
        rows = ["A: Incidental lesion described on the index interpretation.",
                "A: Repeat imaging advised at interval follow-up.",
                "B: Ultrasound images acquired for a separate concern.",
                "A: Scheduling staff left a reminder on the referring clinic's line.",
                "B: Patient declined another examination.",
                "A: Appointment booked for the interval study.",
                "A: Comparison material requested from the referring facility.",
                "B: The report was amended to clarify laterality.",
                "A: The administrative encounter is marked complete.",
                "B: Images acquired during the previous surveillance cycle.",
                "A: The referring office asked for a copy when available."]
        rows.insert(3+i,"A: "+line)
        yield "CTX-"+str(i), dict(selected=str(3+i), finding="A", records={str(j):s for j,s in enumerate(rows)})


def jobs():
    return [dict(custom_id=k,params=body(PROMPT,t,SCHEMA)) for k,t in cases()]


def run_local():
    for k,t in cases():
        file=ROOT/(k+".json")
        if file.exists():
            continue
        data=dict(model=MODEL,system=PROMPT,prompt=json.dumps(t,sort_keys=True),format=SCHEMA,
                  options=dict(seed=42,temperature=0,num_ctx=8192,num_predict=512),stream=False)
        start=time.monotonic()
        raw=request("generate",data)
        write_new(file,dict(raw=raw,body=data,seconds=time.monotonic()-start))


def batch():
    ticket=ROOT/"ticket.json"
    if (ROOT/"results.json").exists():
        return
    auth(poll_only=True)
    if not ticket.exists():
        prior=[summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl")]
        if any(r["pending"] for r in prior) or abs(sum(r["accounted_usd"] for r in prior)+.083612-1.996958)>1e-7:
            raise RuntimeError("Reconcile ledger")
        if (ROOT/"reservation.json").exists():
            raise RuntimeError("Unresolved reservation")
        data=jobs()
        if digest(data)!=read(Path("evaluation/solo/context.json"))["requests"] or len(data)*RESERVE/(2*SCALE)>.06:
            raise RuntimeError("Configuration drift")
        for job in data:
            count=_http("anthropic",{k:v for k,v in job["params"].items() if k!="max_tokens"},count=True)
            if not 0<count["input_tokens"]<=6000:
                raise RuntimeError("Token cap")
        write_new(ROOT/"reservation.json",dict(requests=data,usd=len(data)*RESERVE/(2*SCALE)))
        write_new(ticket,json.loads(batch_http(payload=dict(requests=data))))
    path="/"+read(ticket)["id"]
    while True:
        status=json.loads(batch_http(path))
        if status["processing_status"]=="ended":
            if not (ROOT/"end.json").exists():
                write_new(ROOT/"end.json",status)
            write_new(ROOT/"results.json",[json.loads(line) for line in batch_http(path+"/results").splitlines()])
            return
        time.sleep(30)


if __name__=="__main__":
    {"local":run_local,"batch":batch}[sys.argv[1]]()
