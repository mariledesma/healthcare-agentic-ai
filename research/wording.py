"""Separate synthetic experiment. No caller-provided data. Never read primary stimuli."""
import json
import sys
import time
from pathlib import Path
from research.context_trial import body, batch_http, auth, summary, charge, SCALE, RESERVE, read, write_new
from research.short_agent import obj, string, request, MODEL, _http
from research.provenance import digest

ROOT=Path("results/radiology/wording")
LOCK=Path("evaluation/solo/wording.json")
PAIRS=[
 ("paraphrase","yes","The scan was performed today.","The technologist captured every requested sequence today."),
 ("indirect","yes","Images were acquired yesterday.","Yesterday's requested series is now on my workstation for comparison."),
 ("negation","no","The scan was not performed.","The patient departed before the first image could be obtained."),
 ("interruption","no","No images were acquired. Examination never performed.","The device failed before scanning began. No image data exist."),
 ("hedge","unknown","Uncertain whether imaging was performed.","The interval study might have taken place. This remains unconfirmed."),
 ("ambiguity","unknown","Whether the exam was performed is unknown.","The visit was closed administratively. Imaging status cannot be determined."),
 ("distractor","yes","Interval imaging performed as requested.","Today's image set for this target is complete and ready for interpretation."),
 ("tentative","unknown","Acquisition status unknown after transfer.","The referring office thinks images may exist, but cannot verify this.")
]
BASE="""Classify acquisition in the selected statement only. yes requires affirmative imaging,
no requires explicit denial, unknown includes uncertainty and booking alone. A prefix identifies
the finding. Other findings, visits and previous cycles cannot supply the answer."""
DIRECT=obj(dict(assertion=string(["yes","no","unknown"])))
STRUCT=obj(dict(id=string(),finding=string(),event=string(["PERFORMED","OTHER"]),
                quote=string(),assertion=string(["yes","no","unknown"])))


def examples():
    for i,(category,gold,a,b) in enumerate(PAIRS):
        for side,line in enumerate((a,b)):
            records=["A: Surveillance advised for the incidental opacity.",
                     "B: No images were acquired for the separate nodule.",
                     "A: A study from the previous cycle was performed.",
                     "B: Consent for the procedure remains pending.",
                     "A: Scheduling sent arrival instructions.",
                     "B: Images acquired during a second visit.",
                     "A: A copy of the previous report was requested.",
                     "B: Review is scheduled next week.",
                     "A: Transport request closed."]
            selected="d"+str(1+i)
            records.insert(1+i,"A: "+line)
            yield f"W{i}{side}",dict(finding="A",selected=selected,
                records={"d"+str(j):s for j,s in enumerate(records)})


def jobs():
    for key,data in examples():
        for mode in ("direct","structured"):
            spec=DIRECT if mode=="direct" else STRUCT
            prompt=BASE+(" Return only the assertion." if mode=="direct" else
                " Reconstruct the selected event. Preserve ID and finding and quote the entire line verbatim including prefix. Use PERFORMED for acquisition assertions, even negative or uncertain.")
            yield dict(custom_id=key+"-"+mode,params=body(prompt,data,spec))


def ledger():
    spent=0
    for book in ROOT.parent.glob("*/sonnet_spend.jsonl"):
        s=summary(book)
        if s["pending"]:
            raise RuntimeError("Unsettled generation")
        spent+=s["accounted_usd"]
    for path in ROOT.parent.glob("**/reservation.json"):
        results=read(path.parent/"results.json")
        if len(results)!=len(read(path)["requests"]):
            raise RuntimeError("Incomplete batch")
        for item in results:
            msg=item["result"]["message"]
            if msg["model"]!="claude-sonnet-5-5":
                raise RuntimeError("Model drift")
            spent+=charge(msg["usage"])/(2*SCALE)
    return round(spent,7)


def local():
    for job in jobs():
        path=ROOT/(job["custom_id"]+".json")
        p=job["params"]
        payload=dict(model=MODEL,prompt=p["messages"][0]["content"],system=p["system"],
                     format=p["output_config"]["format"]["schema"],stream=False,
                     options=dict(num_ctx=8192,temperature=0,seed=42,num_predict=512))
        if path.exists():
            if read(path)["body"]!=payload:
                raise RuntimeError("Input changed")
            continue
        start=time.monotonic()
        raw=request("generate",payload)
        write_new(path,dict(body=payload,raw=raw,seconds=time.monotonic()-start))
        print(job["custom_id"],flush=True)


def batch():
    data=list(jobs())
    if read(LOCK)["input"]!=digest(data):
        raise RuntimeError("Study drift")
    if (ROOT/"results.json").exists():
        return
    ticket=ROOT/"ticket.json"
    reserve=len(data)*RESERVE/(2*SCALE)
    if not ticket.exists() and (ledger()!=2.002651 or reserve>.306 or (ROOT/"reservation.json").exists()):
        raise RuntimeError("Ledger drift")
    auth(poll_only=True)
    if not ticket.exists():
        for job in data:
            count=_http("anthropic",{k:v for k,v in job["params"].items() if k!="max_tokens"},count=True)
            if not 0<count["input_tokens"]<=6000:
                raise RuntimeError("Token cap")
        write_new(ROOT/"reservation.json",dict(requests=data,usd=reserve))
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
    {"local":local,"batch":batch}[sys.argv[1]]()
