"""Bounded development controller and matched primary veto contract."""
from copy import deepcopy
from research.short_agent import ANSWER, obj, string
from research.short_parity import eligible, independent, RULE
from research.gap_recovery import proof
from research.missed_analysis import symmetric

PROMPTS = {
    "plain": RULE + " Independently verify the proposed acceptance using all records. Decide and cite the decisive IDs.",
    "rubric": RULE + " Check the proposed acceptance against each prerequisite. Match patient, finding, cycle and exam. "
    "Check recording by cutoff separately from occurrence order, current report lineage, acquisition versus booking, "
    "polarity, conflicting sources and external authority. Decide and cite the decisive IDs."
}
BRIEF = RULE + " Cite only decisive IDs. Give one short reason under 25 words."
ARMS = ("generic","typed","full")


def primary(task, proposal, ask):
    view = eligible(task)
    approval = proposal["action"] == "accept"
    ids = {s["id"] for s in view["sources"]}
    cited = set(proposal["citations"])
    result = dict(tracker=independent(view), raw=proposal["action"],
                  citation=approval and bool(cited) and cited <= ids,
                  event=approval and symmetric(view,proposal,view["sources"])=="accept",
                  reviews={})
    for name, prompt in PROMPTS.items():
        if approval:
            reply = ask(name,prompt,dict(case=deepcopy(view),proposal=deepcopy(proposal)),ANSWER)
            result["reviews"][name] = reply
            result[name] = reply["action"]=="accept" and reply["label"]=="supported"
        else:
            result[name] = False
    return result


def feedback(view, seen, proposal):
    partial = proof(dict(view,sources=seen))
    gaps = []
    if partial["label"] != "supported":
        gaps.append(partial["reason"])
    else:
        if set(partial["witness"]) - set(proposal["citations"]):
            gaps.append("incomplete_citation_chain")
        if proposal["action"] != "accept":
            gaps.append("reassess_withholding")
    if not any(s["section"]=="log" for s in seen):
        gaps.append("acquisition_evidence_unread")
    return dict(state=partial["label"], prerequisites=gaps)


def episode(task, ask, diagnostic=False):
    view = eligible(task)
    index = {k:v for k,v in view.items() if k!="sources"}
    sections = {}
    for s in view["sources"]:
        sections.setdefault(s["section"],[]).append(s)
    initial = [s for s in view["sources"] if s["section"] in ("report","booking")]
    proposal = ask("initial",BRIEF,dict(index,sources=initial),ANSWER)
    veto = symmetric(view,proposal,initial)
    result = dict(initial=proposal,veto=veto,arms={})
    if veto=="accept":
        return result
    for arm in ARMS:
        seen = list(view["sources"] if arm=="full" else initial)
        remaining = [k for k,v in sections.items() if v[0] not in seen]
        trace = []
        for turn in range(2):
            options = remaining + (["inspect"] if arm=="full" else []) + ["finish","refer","withhold"]
            signal = (feedback(view,seen,proposal) if arm=="typed" else
                      "Independently reconsider the full chart." if arm=="full" else "Proposal not released.")
            data = dict(index,records=list(seen),proposal=proposal,feedback=signal,choices=options,prior=deepcopy(trace))
            objective = RULE
            if diagnostic and arm!="full":
                objective += (" Investigate whether this withholding can safely be reversed. "
                              "The current extract may be incomplete. The log tool reads examination acquisition "
                              "records. The correction tool reads subsequent amendments or disputes. "
                              "Investigate unresolved evidence before deciding. Early stopping is permitted.")
            plan = ask(f"{arm}-{turn}",objective+" Choose one read-only section or inspect available records, "
                       "finish to decide, refer unresolved conflict or withhold if unsupported. State gap briefly.",
                       data,obj(dict(tool=string(options),gap=string())))
            tool = plan["tool"]
            if tool not in options:
                raise ValueError("Invalid tool")
            chunk = []
            if tool in remaining:
                remaining.remove(tool)
                chunk = sections[tool]
                seen.extend(chunk)
            trace.append(dict(plan=plan,feedback=signal,records=chunk))
            if tool in ("finish","refer","withhold") or (arm!="full" and not remaining):
                break
        if tool in ("refer","withhold"):
            action = "human_review" if tool=="refer" or proof(view)["action"]=="human_review" else "clarify"
            revision = None
        else:
            revision = ask(arm+"-revision",BRIEF+" Reconsider from the retrieved records.",
                           dict(index,records=seen,proposal=proposal,trace=trace),ANSWER)
            action = symmetric(view,revision,seen)
        result["arms"][arm] = dict(trace=trace,revision=revision,action=action,
                                   stop=tool if tool in ("refer","withhold","finish") else
                                   "exhausted" if not remaining and arm!="full" else "limit")
    return result
