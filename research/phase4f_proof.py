"""Nonexecuting evidence proofs over source metadata and fallible extracted assertions."""
from collections import Counter
import re
from research.radiology import timestamp

KINDS="DOCUMENTED RECOMMENDED ACKNOWLEDGED ASSIGNED ORDERED SCHEDULED PERFORMED REVIEWED CLOSED CANCELED RESOLVED ALTERNATIVE MALIGNANT CONDITION OTHER".split()
ASSERTIONS=["yes","no","conditional","unknown"]
REMOVALS=("identity","time","version","semantic","links","policy","escalation")
ROLES={"clinician","radiologist"}


def lexical(task):
    """Same narrative input, deliberately bounded phrases. No event labels or example IDs."""
    patterns=[
        ("MALIGNANT",r"histology|malignan|pathology"),("CANCELED",r"cancell?ed"),
        ("ALTERNATIVE",r"no further (tests|imaging)"),("CLOSED",r"clos(ure|ed)"),
        ("RESOLVED",r"resolution"),("REVIEWED",r"reviewed"),
        ("ACKNOWLEDGED",r"acknowledg"),("ASSIGNED",r"responsib"),
        ("ORDERED",r"\border\b|ordered"),("SCHEDULED",r"booked|scheduled"),
        ("PERFORMED",r"acqui(red|sition)|performed"),("RECOMMENDED",r"advised|recommend|only if")]
    out=[]
    for d in task["sources"]:
        text=d["body"].lower()
        kind=next((k for k,pat in patterns if re.search(pat,text)),"DOCUMENTED")
        status="yes"
        if re.search("pending|uncertain|unknown",text):
            status="unknown"
        elif "only if" in text:
            status="conditional"
        elif re.search("never|no malignancy|not performed",text):
            status="no"
        out.append(dict(id=d["id"],kind=kind,assertion=status,finding=d["body"].split(":")[0]))
    return out


def decision(task, extracted, remove=None):
    """Return a traceable verdict. Metadata never comes from the reference or LLM."""
    if remove not in (None,*REMOVALS):
        raise ValueError("Unknown removal")
    cutoff=timestamp(task["cutoff"])
    src={s["id"]:s for s in task["sources"]}
    if len(src)!=len(task["sources"]) or not all(src):
        raise ValueError("Duplicate or empty source")
    for s in src.values():
        if (s["patient"]!=task["patient"] or timestamp(s["recorded"])<timestamp(s["occurred"])
                or max(timestamp(s[k]) for k in ("occurred","recorded"))>cutoff):
            raise ValueError("Cross-patient, malformed or unavailable input")
    t=task["target"]
    def result(label,reason,proof=(),action=None):
        if action is None:
            if label=="conflicting":
                action="human_review"
            elif label=="supported":
                action="human_review" if t in {"CLOSED","RESOLVED","ALTERNATIVE"} and remove!="policy" else "accept"
            elif label=="insufficient" and t in {"RECOMMENDED","MALIGNANT"}:
                action="clarify"
            else:
                action="reject"
        if remove=="escalation" and action in ("human_review","clarify"):
            action="reject"
        return dict(label=label,action=action,reason=reason,witness=list(dict.fromkeys(e["id"] for e in proof)),
                    executed=False)

    if Counter(a["id"] for a in extracted)!=Counter(src.keys()):
        return result("insufficient","incomplete_extraction",action="human_review")
    ledger=[]
    for a in extracted:
        d=src[a["id"]]
        if a["kind"] not in KINDS or a["assertion"] not in ASSERTIONS:
            raise ValueError("Invalid event")
        if remove!="identity" and (a["finding"]!=task["finding"] or
                d["body"].partition(":")[0].strip()!=task["finding"] or
                any(d[k]!=task[k] for k in ("cycle","exam"))):
            continue
        ledger.append(dict(d,kind=a["kind"],sign="yes" if remove=="semantic" else a["assertion"],
                           at=timestamp(d["occurred"]),seen=timestamp(d["recorded"])))
    ledger.sort(key=lambda d:(d["at"],d["id"]))
    def prior(a,b):
        return remove=="time" or a["at"]<b["at"]
    def authorized(e):
        return task["roster"].get(e["actor"]) in ROLES

    reports=[e for e in ledger if e["kind"]=="DOCUMENTED" and e["sign"]=="yes"]
    if not reports:
        return result("insufficient","missing_report",action="human_review")
    reports.sort(key=lambda e:e["version"])
    if remove!="version":
        for i,d in enumerate(reports):
            if (d["version"]!=i+1 or not authorized(d) or (i and
                    (d.get("replaces")!=reports[i-1]["id"] or not prior(reports[i-1],d)))):
                return result("insufficient","unresolved_lineage",reports,"human_review")
    report=reports[-1]
    active=[e for e in ledger if remove=="version" or e["version"]==report["version"]]
    def facts(kind):
        return [e for e in active if e["kind"]==kind and e["sign"]=="yes"]
    def conflict(kind):
        negatives=[e for e in active if e["kind"]==kind and e["sign"]=="no"]
        if negatives:
            return result("conflicting" if facts(kind) else "contradicted","explicit_opposition",facts(kind)+negatives)
    def owner(event):
        owners=[a for a in facts("ASSIGNED") if prior(a,event) and authorized(a)]
        if owners and sum(a["at"]==owners[-1]["at"] for a in owners)==1 and owners[-1]["actor"]==event["actor"]:
            return owners[-1]
    def late(deps,sign):
        return remove!="time" and any(e["seen"]>sign["at"] for e in deps)
    def unbound(reason,events):
        return result("insufficient",reason,events,"human_review")
    issue=conflict(t)
    if issue:
        return issue
    positive=facts(t)
    conditional=[e for e in active if e["kind"]=="RECOMMENDED" and e["sign"]=="conditional"]
    cleared=[a for a in conditional if any(c.get("link")==a["id"] and authorized(c) and prior(a,c)
                                          for c in facts("CONDITION"))]
    advice=facts("RECOMMENDED")+cleared
    if t=="RECOMMENDED":
        positive=advice
    if not positive:
        stale=[e for e in ledger if e not in active and e["kind"]==t and e["sign"]=="yes"]
        if stale:
            return result("outdated","replaced_report",stale+[report])
        return result("insufficient","no_current_witness",active)
    if remove=="links":
        return result("supported","event_presence",positive)
    if t=="SCHEDULED":
        remaining=[e for e in positive if not any(c.get("link")==e["id"] and prior(e,c)
                                                  for c in facts("CANCELED"))]
        return (result("supported","active_booking",remaining) if remaining else
                result("insufficient","booking_canceled",positive+facts("CANCELED")))
    if t=="ASSIGNED":
        if not authorized(positive[-1]):
            return unbound("unknown_owner",positive)
    if t=="ACKNOWLEDGED":
        if not any(a.get("link")==b["id"] and prior(b,a) and authorized(a)
                   for a in positive for b in advice):
            return unbound("unlinked_acknowledgment",positive)
    if t not in {"PERFORMED","REVIEWED","RESOLVED","CLOSED","ALTERNATIVE"}:
        return result("supported","direct",positive)

    def proof(e,trail):
        if not e or e["id"] in trail:
            return [],"broken_link"
        trail=trail|{e["id"]}
        k=e["kind"]
        if conflict(k):
            return [],"disputed_dependency"
        if k=="PERFORMED":
            plans=[a for a in advice if prior(a,e)]
            if not plans:
                return [],"no_prior_advice"
            deps=[report,plans[-1]]
            if plans[-1] in cleared:
                predicates=[c for c in facts("CONDITION") if c.get("link")==plans[-1]["id"]
                            and authorized(c) and prior(plans[-1],c) and prior(c,e)]
                if not predicates:
                    return [],"condition_not_met_in_time"
                deps.append(predicates[-1])
            if "external" in e:
                if not e["external"].strip() or not owner(e):
                    return [],"external_authority"
                deps.append(owner(e))
            return deps+[e],None
        signer=owner(e)
        if not signer:
            return [],"unbound_signer"
        if k=="ALTERNATIVE":
            if not re.search(r"because|reason|due to|given",e["body"],re.I):
                return [],"missing_basis"
            deps=[report,signer]
        else:
            allowed={"REVIEWED":["PERFORMED"],"RESOLVED":["REVIEWED"],"CLOSED":["RESOLVED","ALTERNATIVE"]}[k]
            parent=next((p for p in active if p["id"]==e.get("link") and p["kind"] in allowed and p["sign"]=="yes"),None)
            if parent is None or not prior(parent,e):
                return [],"broken_link"
            deps,issue=proof(parent,trail)
            if issue:
                return [],issue
            deps.append(signer)
        if k in {"CLOSED","RESOLVED","ALTERNATIVE"} and late(deps,e):
            return [],"late_at_signoff"
        return deps+[e],None

    failures=[]
    for e in positive:
        chain,issue=proof(e,set())
        if not issue:
            return result("supported","linked_proof",chain)
        failures.append(issue)
    if all(i in {"no_prior_advice","broken_link","condition_not_met_in_time"} for i in failures):
        return result("insufficient",failures[0],active)
    return unbound(failures[-1],active)


def snapshot(task, extracted):
    """Separate historical assertions from active eligibility. Never infer patient-level discharge."""
    verdict=decision(task,extracted)
    index={d["id"]:d for d in task["sources"]}
    if Counter(e["id"] for e in extracted)!=Counter(index.keys()):
        return dict(verdict=verdict,history=[],obligation="reconcile")
    history=[dict(e,version=index[e["id"]]["version"],occurred=index[e["id"]]["occurred"])
             for e in extracted if e["finding"]==task["finding"]
             and index[e["id"]]["body"].partition(":")[0].strip()==task["finding"]
             and all(index[e["id"]][k]==task[k] for k in ("cycle","exam"))]
    history.sort(key=lambda a:(a["occurred"],a["id"]))
    active=max((e["version"] for e in history if e["kind"]=="DOCUMENTED" and e["assertion"]=="yes"),default=0)
    closed=decision(dict(task,target="CLOSED"),extracted)
    old=any(e["kind"]=="CLOSED" and e["version"]<active and e["assertion"]=="yes" for e in history)
    advice=decision(dict(task,target="RECOMMENDED"),extracted)
    if closed["label"]=="supported":
        remaining="confirm_closure"
    elif closed["action"]=="human_review":
        remaining="reconcile"
    elif old:
        remaining="reopen_for_review"
    elif advice["label"]=="supported":
        remaining="open"
    else:
        remaining="confirm_obligation"
    return dict(verdict=verdict,history=history,active_version=active,obligation=remaining)
