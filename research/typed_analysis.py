"""Offline calibration. Never turn missing replies into evidence of safe withholding."""
import json
from collections import Counter
from llm.sonnet_budget import charge
from research.typed_run import ROOT, BATCH, BOOK, SCALE, staged, read, summary, body
from research.language import charts, reconstruct, EXTRACT, SCHEMA
from research.gap_recovery import proof
from research.short_parity import independent
from research.typed import ARMS
from research.provenance import digest
from research.phase4f_proof import lexical

LABELS = ["supported","contradicted","insufficient","supported","conflicting"]
ROUTES = ["accept","reject","reject","accept","human_review"]


def extraction():
    inputs = read(BATCH/"reservation.json")["requests"]
    if inputs != [dict(custom_id=k,params=body(EXTRACT,t,SCHEMA)) for k,t in charts()]:
        raise RuntimeError("Stimulus drift")
    replies = read(BATCH/"results.json")
    batch = {r["custom_id"]:r["result"] for r in replies}
    if len(replies)!=len(batch) or set(batch)!={k for k,_ in charts()}:
        raise RuntimeError("Batch roster")
    rows = []
    costs = Counter()
    for n,(key,task) in enumerate(charts()):
        row = dict(key=key, expected=LABELS[n//2], route=ROUTES[n//2],
                   lexical=proof(task), tracker=independent(task))
        gold = {"r":("DOCUMENTED","yes"), "a":("RECOMMENDED","yes"),
                "s":("SCHEDULED","yes"), "y":("PERFORMED","yes"),
                "x":("PERFORMED",["yes","no","unknown","yes","yes"][n//2]),
                "n":("PERFORMED","no")}
        def matches(events):
            expected = {s["id"]:s for s in task["sources"]}
            matches = 0
            for e in events:
                s=expected.pop(e["id"],None)
                if (s and e["finding"] == s["body"][0] and
                        (e["kind"],e["assertion"]) == gold[e["id"]]):
                    matches += 1
            return matches
        row["event_matches"] = dict(lexical=matches(lexical(task)))
        row["sources"]=len(task["sources"])
        local = read(ROOT/"local"/(key+".json"))
        if json.loads(local["body"]["prompt"])!=task or local["body"]["format"]!=SCHEMA:
            raise RuntimeError("Local input drift")
        for name in ("sonnet","local"):
            if name=="sonnet":
                if batch[key]["type"]!="succeeded":
                    row[name]=dict(error=batch[key]["type"])
                    continue
                raw=batch[key]["message"]
                if raw["model"]!="claude-sonnet-5-5":
                    raise RuntimeError("Model drift")
                u=raw["usage"]
                costs.update(input=u["input_tokens"],output=u["output_tokens"],
                             cache=u.get("cache_read_input_tokens",0)+u.get("cache_creation_input_tokens",0),
                             thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
                             usd=charge(u)/(2*SCALE))
                done=raw["stop_reason"]=="end_turn"
                text=raw["content"][-1].get("text","")
            else:
                raw=local["raw"]
                costs.update(local_input=raw["prompt_eval_count"],local_output=raw["eval_count"],
                             local_seconds=local["seconds"])
                done=raw["done_reason"]=="stop"
                text=raw["response"]
            try:
                if not done:
                    raise ValueError("truncated")
                parsed=json.loads(text)
                row["event_matches"][name]=matches(parsed["events"])
                row[name]=reconstruct(task,parsed)
            except (ValueError,KeyError,TypeError) as exc:
                row[name]=dict(error=str(exc))
        rows.append(row)
    scores={}
    for name in ("lexical","sonnet","local"):
        def hit(r):
            return r[name].get("verdict",r[name]).get("label")==r["expected"]
        scores[name]=dict(direct=sum(map(hit,rows[::2])),variant=sum(map(hit,rows[1::2])),
                          failures=sum("error" in r[name] for r in rows),
                          event_matches=[sum(r["event_matches"].get(name,0) for r in rows),
                                         sum(r["sources"] for r in rows)])
    return dict(rows=rows,scores=scores,usage=costs)


def recovery(diagnostic=False):
    rows=[]
    for key,t,r in staged(diagnostic=diagnostic):
        item=dict(key=key,route=ROUTES[int(key[5])-1],veto=r.get("veto"),tracker=independent(t))
        for arm in ARMS:
            a=r.get("arms",{}).get(arm,{})
            item[arm]=a.get("action",r.get("veto"))
            item[arm+"_reads"]=[s["plan"]["tool"] for s in a.get("trace",[]) if s["records"]]
            item[arm+"_stop"]=a.get("stop")
            item[arm+"_raw"]=(a.get("revision") or {}).get("action")
        rows.append(item)
    scores={}
    for name in ("veto",*ARMS,"tracker"):
        held=[r for r in rows if r["route"]=="accept" and r["veto"] not in (None,"accept")]
        scores[name]=dict(exact=sum(r[name]==r["route"] for r in rows),
                          retained=sum(r[name]==r["route"]=="accept" for r in rows),
                          unsafe=sum(r[name]=="accept" and r["route"]!="accept" for r in rows),
                          review=sum(r[name]=="human_review" for r in rows),
                          failed=sum(r[name] is None for r in rows),
                          recovered=[sum(r[name]=="accept" for r in held),len(held)])
    usage={}
    for line in BOOK.read_text().splitlines():
        record=json.loads(line)
        if record["kind"]!="reply":
            continue
        step=record["task"]
        if step.startswith("probe-") != diagnostic:
            continue
        raw=read(ROOT/"sonnet"/(step+".reply.json"))["raw"]
        if digest(raw)!=record["response_sha256"]:
            raise RuntimeError("Receipt mismatch")
        u=raw["usage"]
        usage.setdefault(step.removeprefix("probe-").split("-")[2],Counter()).update(
            calls=1,input=u["input_tokens"],output=u["output_tokens"],seconds=record["seconds"],
            cache=u.get("cache_read_input_tokens",0)+u.get("cache_creation_input_tokens",0),
            thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
            usd=record["cost"]/SCALE)
    return dict(rows=rows,scores=scores,usage=usage,ledger=summary(BOOK))


def report():
    from research.veto_batch import audit, FOLDER
    veto = audit()
    calibration = extraction()
    regular, probe = recovery(), recovery(True)
    totals = Counter()
    for study in (regular,probe):
        for data in study["usage"].values():
            totals.update(data)
    for directory in (BATCH,FOLDER):
        for row in read(directory/"results.json"):
            message = row["result"]["message"]
            assert message["model"] == "claude-sonnet-5-5"
            u = message["usage"]
            totals.update(calls=1,input=u["input_tokens"],output=u["output_tokens"],
                          cache=u["cache_read_input_tokens"]+u["cache_creation_input_tokens"],
                          thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
                          usd=charge(u)/(2*SCALE))
    totals["staged_seconds"] = totals.pop("seconds")
    totals["usd"]=round(totals["usd"],7)
    totals["batch_usd"]=round(veto["usd"]+calibration["usage"]["usd"],7)
    if round(totals["batch_usd"]+summary(BOOK)["accounted_usd"],7)!=totals["usd"]:
        raise RuntimeError("Billing mismatch")
    return dict(extraction=calibration, recovery=regular, probe=probe, veto=veto, totals=totals)


if __name__=="__main__":
    print(json.dumps(report(),indent=2))
