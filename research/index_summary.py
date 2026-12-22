"""Offline inventory of observed development costs and tool use."""
import json
from research.index_trial import ROOT, BOOK, summary, cases


def read(path):
    return json.loads(path.read_text())


def report(folder):
    calls=[read(p) for p in sorted(folder.glob("*.reply.json"))]
    usage=[c["raw"].get("usage",c["raw"]) for c in calls]
    episodes={}
    for key,_ in cases():
        path=folder/(key+".json")
        if path.exists():
            r=read(path)
            episodes[key]=dict(tools=[x["plan"]["tool"] for x in r["trace"]],
                documents=r["retrieved"],agent=r["proposal"]["action"],
                direct=r["direct"]["action"],matched=r["matched"]["action"],
                routes=r["comparison"])
        else:
            episodes[key]="incomplete" if list(folder.glob(key+"-*.input.json")) else "unattempted"
    return dict(episodes=episodes,calls=len(calls),reuses=len(list(folder.glob("*.reuse.json"))),
                input=sum(r.get("input_tokens",r.get("prompt_eval_count",0)) for r in usage),
                output=sum(r.get("output_tokens",r.get("eval_count",0)) for r in usage),
                seconds=sum(r["seconds"] for r in calls),
                thinking=sum(r.get("output_tokens_details",{}).get("thinking_tokens",0) for r in usage),
                cache=sum(r.get("cache_creation_input_tokens",0)+r.get("cache_read_input_tokens",0) for r in usage))


if __name__=="__main__":
    print(json.dumps(dict(ledger=summary(BOOK),runs={p:report(ROOT/p) for p in ("sonnet","local","local_enum")}),indent=2))
