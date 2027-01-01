"""Bounded primary controller. Only invoke through a frozen synthetic transport."""
from copy import deepcopy
from research.short_agent import obj, string, ANSWER
from research.short_parity import eligible, RULE
from research.typed import primary

PLAN = RULE + """ Investigate the target obligation before deciding. Choose unread document IDs
from the directory to check acquisition, current advice and any outstanding contradictions.
You may read multiple documents. Finish when further reads are unnecessary. State the gap briefly."""
FINAL = RULE + " Propose one advisory disposition with decisive citations and a reason under 35 words."


def episode(task, ask):
    view=eligible(task)
    remaining={s["id"]:s for s in view["sources"]}
    context={k:v for k,v in view.items() if k!="sources"}
    seen=[]
    trace=[]
    stop="limit"
    for i in range(4):
        if not remaining:
            stop="exhausted"
            break
        directory=[{k:s[k] for k in ("id","exam","cycle","recorded")} for s in remaining.values()]
        schema=obj(dict(read=dict(type="array",items=string(list(remaining))),gap=string()))
        plan=ask(f"read{i}",PLAN+" Return an empty list to finish after at least one read.",
                 dict(context,directory=directory,observations=deepcopy(seen)),schema)
        ids=plan["read"]
        if len(ids)!=len(set(ids)) or not set(ids)<=remaining.keys() or (not ids and not seen):
            raise ValueError("Unavailable or duplicate document, or empty first action")
        records=[remaining.pop(uid) for uid in ids]
        trace.append(dict(plan=plan,records=records))
        if not ids:
            stop="finish"
            break
        seen.extend(records)
    if not remaining:
        stop="exhausted"
    proposal=ask("proposal",FINAL,dict(context,sources=seen),ANSWER)
    decisions=primary(view,proposal,ask)
    # A legitimate ID guessed without reading cannot support release.
    visible=set(proposal["citations"])<={s["id"] for s in seen}
    decisions["event"]=decisions["event"] and visible
    return dict(trace=trace,stop=stop,proposal=proposal,visible=visible,
                comparisons=decisions,advisory_release=decisions["event"],executed=False)
