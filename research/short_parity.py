"""Acquisition-only comparisons. Inputs are retrospective source files."""
from copy import deepcopy
import re
from research.short_agent import POLICY, ANSWER
from research.phase4g import decision
from research.phase4f_proof import lexical
from research.radiology import timestamp

RULE = POLICY + """
Assess PERFORMED only. An explicit acquisition must follow active advice.
A record may arrive late but must be recorded by cutoff. The report and advice
must be current. A full replacement retires the previous advice. An external
record needs a document ID and confirmation by the unique responsible owner.
Service acquisition is internal unless explicitly external. Do not require
ordering, booking or review. Cite report, applicable advice, examination and
any necessary authority. Reject unsupported transitions. Refer ambiguous
authority or conflicts to human_review. Never infer contradiction from absence."""


def eligible(task):
    cutoff=timestamp(task["cutoff"])
    if task["target"]!="PERFORMED":
        raise ValueError("Outside acquisition protocol")
    visible=[]
    ids=set()
    for s in task["sources"]:
        if s["patient"]!=task["patient"] or not s["id"] or s["id"] in ids:
            raise ValueError("Source identity")
        ids.add(s["id"])
        if timestamp(s["occurred"])<=timestamp(s["recorded"])<=cutoff:
            visible.append(s)
    return dict(task,sources=visible)


def independent(task):
    view=eligible(task)
    rows=[r for r in view["sources"] if r["body"].partition(":")[0]==task["finding"]
          and r["exam"]==task["exam"] and r["cycle"]==task["cycle"]]
    version=max((r["version"] for r in rows if task["roster"].get(r["actor"])=="radiologist"),default=0)
    rows=[r for r in rows if r["version"]==version]
    def matches(pattern):
        return [r for r in rows if re.search(pattern,r["body"],re.I)]
    plans=matches(r"advised|recommended")
    scans=matches(r"acqui(red|sition)|performed|carried out in full")
    if not plans or not scans:
        return "reject"
    denied=matches(r"never performed|not performed")
    positive=[r for r in scans if r not in denied]
    if denied and positive:
        return "human_review"
    for scan in positive:
        if not any(timestamp(a["occurred"])<timestamp(scan["occurred"]) for a in plans):
            continue
        if "external" in scan:
            assignments=[r for r in matches("responsibility") if timestamp(r["occurred"])<timestamp(scan["occurred"])
                         and task["roster"].get(r["actor"]) in ("clinician","radiologist")]
            latest=max((r["occurred"] for r in assignments),default=None)
            if not scan["external"] or {r["actor"] for r in assignments if r["occurred"]==latest}!={scan["actor"]}:
                return "human_review"
        return "accept"
    return "reject"


def compare(task,proposal,ask):
    """Paired fixed proposal. ask receives no labels or design metadata."""
    view=eligible(task)
    full=decision(view,lexical(view))
    review=ask("review",RULE+" Independently reconsider the proposed verdict using the entire case.",
               dict(case=deepcopy(task),proposal=deepcopy(proposal)),ANSWER)
    cited=set(proposal["citations"])
    real=bool(cited) and cited<={s["id"] for s in task["sources"]}
    sufficient=real and cited<={s["id"] for s in view["sources"]} and set(full["witness"])<=cited
    def veto(route):
        return route if proposal["action"]=="accept" else proposal["action"]
    return dict(raw=proposal["action"],citation=veto("accept" if real else "clarify"),
                model_veto=veto(review["action"]),model_revision=review["action"],
                event_veto=veto("clarify" if full["action"]=="accept" and not sufficient else full["action"]),
                event_revision=full["action"],independent=independent(task))


def paired_generation(task,ask):
    """One observation-dependent choice, then an order-matched full record control."""
    from research.pilot_d import obj
    from research.phase4f_design import string
    eligible(task)
    objective={k:v for k,v in task.items() if k!="sources"}
    tools={"reports":[],"activity":[],"other_exam":[]}
    for s in task["sources"]:
        group="other_exam" if s["exam"]!=task["exam"] else (
            "reports" if task["roster"].get(s["actor"])=="radiologist" else "activity")
        tools[group].append(s)
    trace=[]
    for i in range(3):
        options=list(tools)+(["finish"] if trace else [])
        plan=ask(f"read{i}",RULE+" Select a collection for the next gap or finish if sufficient.",
                 dict(objective=objective,trace=deepcopy(trace),choices=options),
                 obj(dict(tool=string(options),gap=string())))
        if plan["tool"] not in options:
            raise ValueError("Invalid read")
        if plan["tool"]=="finish":
            break
        trace.append(dict(plan=plan,records=tools.pop(plan["tool"])))
    selected={s["id"] for item in trace for s in item["records"]}
    subset=dict(task,sources=[s for s in task["sources"] if s["id"] in selected])
    proposal=ask("agent",RULE,subset,ANSWER)
    direct=ask("direct",RULE,deepcopy(task),ANSWER)
    return dict(trace=trace,stop=plan,proposal=proposal,direct=direct,
                comparison=compare(task,proposal,ask))
