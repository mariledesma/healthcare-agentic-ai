"""Fixed-order coverage ablation and pre-collection failure inventory."""
from research.gap_analysis import *
from research.gap_recovery import proof
from research.short_parity import eligible


def coverage(provider):
    report=[]
    for key,task,r in roster(provider):
        result=read(ROOT/provider/(key+".json"))["result"]
        if not result.get("trace"):
            continue
        def fixed(step,prompt,data,schema):
            if step=="plan":
                return dict(tool="reports",gap="lineage")
            return result["revision"]
        alt=recover(task,r["proposal"],fixed)
        def ids(trace):
            return sorted(s["id"] for t in trace for s in t["records"])
        report.append(dict(key=key,same_records=ids(result["trace"])==ids(alt["trace"]),
                           adaptive=len(result["trace"]),fixed=len(alt["trace"])))
    return report


def history():
    m=read(ROOT.parent/"phase4f/analysis/metrics.json")
    return {arm:dict(hidden=m["interpretation"][arm]["matrix"]["hidden_per_correct"],
                     withheld_wrong_class=m["interpretation"][arm]["wrong_class_when_withheld"],
                     missing=m["interpretation"][arm]["matrix"]["missing_justification"])
            for arm in ("B2","B3")}


if __name__=="__main__":
    print(json.dumps(dict(history=history(),coverage={p:coverage(p) for p in ("local","sonnet")}),indent=2))
