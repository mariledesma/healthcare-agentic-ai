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
                         unnecessary=[sum(d[arm]=="human_review" and labels[k]["route"]!="human_review"
                                          for k,d in decisions.items()),
                                      sum(r["route"]!="human_review" for r in labels.values())],
                         failures=sum(d[arm] is None for d in decisions.values()),
                         n=len(labels))
        for group,positive in (("retained",True),("unsupported",False)):
            keys=[k for k,v in labels.items() if (v["support"]=="supported")==positive]
            result[arm][group]=[sum(decisions[k][arm]=="accept" for k in keys),len(keys)]
    return result


def summarize():
    from research.solo_run import BOOK, WORK, collect, read
    from llm.sonnet_budget import SCALE
    import json
    rows=dict(collect())
    decisions={k:r["comparisons"] for k,r in rows.items()}
    path=WORK/"justifications.json"
    if not path.exists():
        raise ValueError("Complete observable justification audit before scoring")
    notes=read(path)
    result=report(read(WORK/"reference.lock.json")["labels"],decisions,notes)
    if notes is not None:
        from research.solo_run import checked, masked
        counts=Counter()
        for unit in checked():
            k=unit["key"]
            note=notes[k]
            case=masked(unit["task"])[0]
            proposal=rows[k].get("proposal")
            if note["case"]!=case or note["proposal"]!=proposal:
                raise ValueError("Author packet drift")
            if proposal:
                if (note["citations"] not in ("sufficient","insufficient","unevaluable") or
                    not isinstance(note["decisive"],list) or
                    not set(note["decisive"])<={s["id"] for s in case["sources"]} or not note["basis"].strip()):
                    raise ValueError("Incomplete citation audit")
                counts[note["citations"]]+=1
        result["citation_audit"]=counts
    tools=Counter()
    for r in rows.values():
        if "observed" in r:
            tools["partial_failure_sources"]+=len(r["observed"])
        if r.get("trace"):
            tools["first_pass_sources"]+=len(r["trace"][0]["records"])
            tools["multi_read"]+=sum(bool(t["records"]) for t in r["trace"])>1
        tools["reads"]+=sum(bool(t["records"]) for t in r.get("trace",[]))
        tools["sources"]+=sum(len(t["records"]) for t in r.get("trace",[]))
        tools[r.get("stop","failure")]+=1
    result["tools"]=tools
    result["errors"]=Counter(e for r in rows.values() for e in r["errors"].values())
    usage=Counter()
    for line in BOOK.read_text().splitlines():
        v=json.loads(line)
        if v["kind"]=="reserve":
            continue
        u=v.get("usage",{})
        usage.update(calls=1,seconds=v["seconds"],usd=v["cost"]/SCALE,
                     input=u.get("input_tokens",0),output=u.get("output_tokens",0),
                     thinking=u.get("output_tokens_details",{}).get("thinking_tokens",0),
                     cache=u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0))
    return dict(result,usage=usage)


def prepare_justifications():
    from research.solo_run import WORK, checked, masked, collect, write_new
    tasks={u["key"]:masked(u["task"])[0] for u in checked()}
    packet={k:dict(case=tasks[k],proposal=r.get("proposal"),basis="",validity="",citations="",decisive=[])
            for k,r in collect()}
    write_new(WORK/"justifications.json",packet)


if __name__=="__main__":
    import sys,json
    if sys.argv[1:]==["prepare"]:
        prepare_justifications()
    elif sys.argv[1:]==["score"]:
        print(json.dumps(summarize(),indent=2))
