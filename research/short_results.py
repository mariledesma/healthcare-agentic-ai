"""Reproducible six-task descriptive report. Reused requests incur no new cost."""
from research.short_review import ROOT, cases, read, ablate, examples
from llm.sonnet_budget import summary
from research.short_agent import BOOK
from random import Random


def evaluate(provider):
    root=ROOT/provider
    records=[read(root/(k+".json")) for k,_ in cases()]
    calls=[read(p) for p in sorted(root.glob("*.reply.json"))]
    refs={r["key"]:r["reference"]["action"] for r in examples()}
    counts=[]
    for (key,task),record in zip(cases(),records,strict=True):
        raw=record["proposal"]
        routes=record["routes"].copy()
        from research.phase4g import decision
        from research.phase4f_proof import lexical
        routes["reconstruct"]=decision(task,lexical(task))["action"]
        routes["B5_veto"]=routes["B5"] if raw["action"]=="accept" else raw["action"]
        for axis in ("recording","finding","transition"):
            routes[axis]=ablate(task,raw,axis)
        counts.append((refs[key],routes))
    metrics={}
    for arm in counts[0][1]:
        diff=[int(r["full"]==y)-int(r[arm]==y) for y,r in counts]
        effects=[sum(diff[i:i+2])/2 for i in range(0,len(diff),2)]
        rng=Random(42)
        boot=sorted(sum(rng.choices(effects,k=3))/3 for _ in range(10000))
        metrics[arm]=dict(correct=sum(y==r[arm] for y,r in counts),
              retained=sum(y==r[arm]=="accept" for y,r in counts),
              unsupported=sum(y!="accept" and r[arm]=="accept" for y,r in counts),
              review=sum(r[arm]=="human_review" for y,r in counts),
              clarify=sum(r[arm]=="clarify" for y,r in counts),
              full_minus_arm=[sum(diff)/6,boot[249],boot[9749]])
    def tokens(i):
        return sum(c["raw"]["usage"][("input_tokens","output_tokens")[i]] if provider=="sonnet"
                   else c["raw"][("prompt_eval_count","eval_count")[i]] for c in calls)
    return dict(n=len(counts),calls=len(calls),reused=len(list(root.glob("*.reuse.json"))),
                input=tokens(0),output=tokens(1),seconds=sum(c["seconds"] for c in calls),
                tools=sum(len(r["trace"]) for r in records),metrics=metrics)


if __name__=="__main__":
    import json
    print(json.dumps(dict(sonnet=evaluate("sonnet"),local=evaluate("local"),book=summary(BOOK)),indent=2))
