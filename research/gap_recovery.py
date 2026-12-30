"""Experimental acquisition recovery. References never enter recover()."""
from copy import deepcopy
from research.short_parity import eligible, decision, lexical, RULE, compare
from research.short_agent import obj,string,ANSWER

PLAN = obj(dict(tool=string(["reports","exam","authority","disputes"]),
                gap=string(["lineage","occurrence","scope","conflict","ownership","timing"])))
GOAL = RULE + """
Audit the proposal for a possible gap. Select the most informative read-only section first.
Reports include advice and amendments, exam includes acquisition and booking, authority includes
assignments, disputes contains negative statements. Do not assume a missing record is negative."""
REVISE = RULE + """
Use the retrieved records to correct or retain the original disposition. Independently infer
the evidence class and give a brief reason with dates or IDs. Cite every prerequisite for acceptance.
A missing or unrelated acquisition is insufficient. A current explicit denial is contradicted."""


def proof(task):
    return decision(task,lexical(task))


def gate(view,proposal):
    return compare(view,proposal,lambda *args:proposal)["event_veto"]


def recover(task,proposal,ask):
    view=eligible(task)
    records=view["sources"]
    visible={s["id"] for s in records}
    if not set(proposal["citations"])<=visible:
        raise ValueError("Unsafe prior proposal. Regenerate on eligible snapshot.")
    original=gate(view,proposal)
    if original=="accept" and proposal["label"]=="supported":
        return dict(action=original,revision=proposal,trace=[],stop="verified")
    sections={}
    for s,a in zip(records,lexical(view),strict=True):
        kind=a["kind"]
        section=("disputes" if a["assertion"]=="no" else
                 "authority" if kind=="ASSIGNED" else
                 "reports" if kind in ("DOCUMENTED","RECOMMENDED") else "exam")
        sections.setdefault(section,[]).append(s)
    context={k:v for k,v in view.items() if k!="sources"}
    evidence=[]
    trace=[]
    index={k:[dict(id=r["id"],exam=r["exam"],cycle=r["cycle"],version=r["version"])
              for r in rows] for k,rows in sections.items()}
    plan=ask("plan",GOAL,dict(objective=context,index=index,proposal=proposal),PLAN)
    tool=plan["tool"]
    for _ in range(4):
        chunk=sections.pop(tool,[])
        evidence.extend(chunk)
        partial=proof(dict(context,sources=evidence))
        trace.append(dict(tool=tool,records=chunk,observed=partial["reason"]))
        if partial["label"]=="conflicting":
            break
        needs=["reports","exam","disputes"]
        if any("external" in e for e in evidence):
            needs.append("authority")
        tool=next((k for k in needs if k in sections),None)
        if tool is None:
            break
    revision=ask("revision",REVISE,dict(objective=context,original=proposal,reads=trace),ANSWER)
    verdict=proof(view)
    action=gate(view,revision)
    if verdict["action"]=="human_review":
        action="human_review"
    elif action=="accept" and (revision["label"]!="supported" or
                               not set(revision["citations"])<={r["id"] for r in evidence}):
        action="clarify"
    return dict(action=action,plan=plan,trace=trace,revision=revision,verification=verdict,
                stop="review" if action=="human_review" else "resubmitted")
