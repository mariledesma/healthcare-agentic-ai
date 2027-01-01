"""Offline paired comparison and optional single-author observable explanation audit."""
from collections import Counter
from research.primary_stats import analyze


def joint(labels, decisions, notes):
    if set(labels)!=set(decisions) or set(notes)!=set(labels):
        raise ValueError("Missing states")
    cells=Counter({d+"/"+v:0 for d in ("correct","incorrect") for v in ("valid","invalid")})
    excluded=Counter()
    for key,ref in labels.items():
        action=decisions[key]["raw"]
        rating=notes[key]["validity"]
        if action is None:
            excluded["generation_failure"]+=1
        elif rating in ("missing","unevaluable"):
            excluded[rating]+=1
        elif rating in ("valid","invalid") and notes[key]["basis"].strip():
            d="correct" if action==ref["route"] else "incorrect"
            cells[d+"/"+rating]+=1
        else:
            raise ValueError("Unresolved author justification")
    hidden=cells["correct/invalid"]
    return dict(cells=cells,excluded=excluded,hidden_correct=[hidden,hidden+cells["correct/valid"]],
                hidden_evaluable=[hidden,sum(cells.values())],total=len(labels))


def report(labels, decisions, notes=None):
    result=analyze(labels,decisions)
    result["joint"]=joint(labels,decisions,notes) if notes is not None else "pending author coding"
    for arm in ("raw","tracker"):
        result[arm]=dict(exact=sum(d[arm]==labels[k]["route"] for k,d in decisions.items()),
                         review=sum(d[arm]=="human_review" for d in decisions.values()),
                         n=len(labels))
    return result
