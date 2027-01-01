"""Offline scoring only. An indexed source is given, so this is not a retrieval task."""
from research.context_trial import ROOT, read, jobs, cases, TEXT, lexical, SCALE, charge, digest
from pathlib import Path
import json


def score():
    design=read(Path("evaluation/solo/context.json"))
    if digest(jobs())!=design["requests"] or read(ROOT/"reservation.json")["requests"]!=jobs():
        raise ValueError("Input drift")
    replies=read(ROOT/"results.json")
    batch={b["custom_id"]:b["result"] for b in replies}
    if len(batch)!=len(replies) or len(batch)!=len(TEXT):
        raise ValueError("Incomplete batch")
    rows=[]
    totals=dict(input=0,output=0,cache=0,thinking=0,local_input=0,local_output=0,local_seconds=0,usd=0)
    for i,(k,t) in enumerate(cases()):
        uid=t["selected"]
        line=t["records"][uid]
        a=lexical(dict(sources=[dict(id=uid,body=line)]))[0]
        row=dict(key=k,expected=design["expected"][i],
                 lexical=a["assertion"] if a["kind"]=="PERFORMED" else "unknown")
        local=read(ROOT/(k+".json"))
        if json.loads(local["body"]["prompt"])!=t:
            raise ValueError("Local drift")
        for name in ("local","sonnet"):
            if name=="local":
                raw=local["raw"]
                totals["local_seconds"]+=local["seconds"]
                totals["local_input"]+=raw["prompt_eval_count"]
                totals["local_output"]+=raw["eval_count"]
                ok=raw["done_reason"]=="stop"
                text=raw["response"]
            else:
                if batch[k]["type"]!="succeeded":
                    raise ValueError("Unsettled batch")
                msg=batch[k]["message"]
                if msg["model"]!="claude-sonnet-5-5":
                    raise ValueError("Unexpected provider model")
                usage=msg["usage"]
                totals["input"]+=usage["input_tokens"]
                totals["output"]+=usage["output_tokens"]
                totals["cache"]+=usage["cache_creation_input_tokens"]+usage["cache_read_input_tokens"]
                totals["thinking"]+=usage.get("output_tokens_details",{}).get("thinking_tokens",0)
                totals["usd"]+=charge(usage)/(2*SCALE)
                ok=msg["stop_reason"]=="end_turn"
                text=msg["content"][-1].get("text","")
            ans=json.loads(text) if ok else {}
            row[name]=ans.get("assertion") if (ans.get("id"),ans.get("finding"),ans.get("quote"))==(uid,"A",line) else None
        rows.append(row)
    return dict(rows=rows,usage=totals,correct={a:sum(r[a]==r["expected"] for r in rows)
                                             for a in ("lexical","local","sonnet")})


if __name__=="__main__":
    print(json.dumps(score(),indent=2))
