"""Score paired indexed assertions. Every failed row remains in its denominator."""
from collections import Counter
from random import Random
from research.wording import ROOT, LOCK, jobs, read, examples, digest, charge, SCALE
from research.phase4f_proof import lexical
import json


def parse(raw, mode, target):
    if raw.get("stop_reason", raw.get("done_reason")) not in ("stop","end_turn"):
        return None, False, "truncated"
    try:
        obj=json.loads(raw["response"] if "response" in raw else raw["content"][-1]["text"])
        fields={"assertion"} if mode=="direct" else {"assertion","quote","id","finding","event"}
        if set(obj)!=fields or not all(isinstance(v,str) for v in obj.values()) or obj["assertion"] not in ("yes","no","unknown"):
            raise ValueError
        if mode=="structured" and obj["event"] not in ("PERFORMED","OTHER"):
            raise ValueError
    except (ValueError,KeyError,TypeError,IndexError,AttributeError):
        return None,False,"malformed"
    uid=target["selected"]
    grounded=mode=="structured" and (obj["id"],obj["quote"],obj["finding"],obj["event"])==(
        uid,target["records"][uid],target["finding"],"PERFORMED")
    return obj["assertion"],grounded,None


def score():
    design=read(LOCK)
    data=list(jobs())
    results=read(ROOT/"results.json")
    replies={r["custom_id"]:r["result"] for r in results}
    if (digest(data)!=design["input"] or read(ROOT/"reservation.json")["requests"]!=data
        or len(results)!=len(data) or set(replies)!={j["custom_id"] for j in data}):
        raise ValueError("Batch drift")
    stats=Counter()
    rows=[]
    for i,(key,t) in enumerate(examples()):
        cat,gold,*_=design["pairs"][i//2]
        lex=lexical(dict(sources=[dict(id=t["selected"],body=t["records"][t["selected"]])]))[0]
        r=dict(key=key,category=cat,gold=gold,lexical=lex["assertion"] if lex["kind"]=="PERFORMED" else "unknown",errors={})
        for j,mode in enumerate(("direct","structured")):
            uid=key+"-"+mode
            local=read(ROOT/(uid+".json"))
            p=data[2*i+j]["params"]
            if (local["body"]["system"]!=p["system"] or local["body"]["prompt"]!=p["messages"][0]["content"]
                or local["body"]["format"]!=p["output_config"]["format"]["schema"]):
                raise ValueError("Provider parity")
            for name in ("local","sonnet"):
                label=name+"_"+mode
                if name=="local":
                    raw=local["raw"]
                    stats.update(local_seconds=local["seconds"],local_input=raw["prompt_eval_count"],local_output=raw["eval_count"])
                elif replies[uid]["type"]=="succeeded":
                    raw=replies[uid]["message"]
                    if raw["model"]!=p["model"]:
                        raise ValueError("Unexpected model")
                    u=raw["usage"]
                    stats.update(input=u["input_tokens"],output=u["output_tokens"],usd=charge(u)/(2*SCALE),
                                 cache=u["cache_read_input_tokens"]+u["cache_creation_input_tokens"],
                                 thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0))
                else:
                    r["errors"][label]=replies[uid]["type"]
                    r[label]=None
                    if mode=="structured":
                        r[name+"_strict"]=None
                    continue
                value,valid,error=parse(raw,mode,t)
                r[label]=value
                if error:
                    r["errors"][label]=error
                if mode=="structured":
                    r[name+"_strict"]=value if valid else None
        rows.append(r)
    metrics={}
    for k in rows[0].keys()-{"key","gold","category","errors"}:
        hit=[int(r[k]==r["gold"]) for r in rows]
        metrics[k]=dict(correct=sum(hit),first=sum(hit[::2]),second=sum(hit[1::2]),
                        both=sum(a*b for a,b in zip(hit[::2],hit[1::2])),
                        invariant=sum(a[k] is not None and a[k]==b[k] for a,b in zip(rows[::2],rows[1::2])))
    contrasts={}
    for left,right in [("sonnet_direct","lexical"),("local_direct","lexical"),
                       ("sonnet_structured","sonnet_direct"),("local_structured","local_direct")]:
        deltas=[int(r[left]==r["gold"])-int(r[right]==r["gold"]) for r in rows]
        pairs=[a+b for a,b in zip(deltas[::2],deltas[1::2])]
        rng=Random(42)
        samples=sorted(sum(rng.choices(pairs,k=8))/16 for _ in range(10000))
        contrasts[left+"-"+right]=[sum(deltas)/16,samples[250],samples[9750]]
    return dict(rows=rows,metrics=metrics,contrasts=contrasts,usage=stats)


if __name__=="__main__":
    print(json.dumps(score(),sort_keys=True,indent=2))
