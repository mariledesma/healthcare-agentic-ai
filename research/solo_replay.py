"""Development-only contrasts on six previously scored histories per generator."""
import json
from research.primary_stats import paired
from research.typed_analysis import report
from research.natural_analysis import analyze
from research.context_trial import ROOT, read


def replay():
    rows=report()["veto"]["rows"]
    results={}
    for provider in ("sonnet","compact"):
        source=analyze(provider)
        group=[]
        for r in rows:
            if not r["key"].startswith(provider+"-"):
                continue
            # Here each history contributes one view. This is not the primary roster.
            group.append(dict(r,unit=r["key"],cluster=r["key"],
                              ratings=dict(support="supported" if r["route"]=="accept" else "other")))
        results[provider]={arm:paired(group,"event",arm) for arm in ("citation","plain","rubric")}
        results[provider]["raw_unsafe"]=source["scores"]["initial"]["raw_unsafe"]
    results["context_polarity_only"]=sum(json.loads(read(ROOT/(r["key"]+".json"))["raw"]["response"])["assertion"]
        ==r["expected"] for r in read(ROOT/"score.json")["rows"])
    return results


if __name__=="__main__":
    print(json.dumps(replay(),indent=2))
