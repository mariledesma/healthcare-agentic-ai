"""Phase 4 synthetic decision support. This module has no clinical execution capability."""
from dataclasses import dataclass
from evaluation.audit_logger import AuditLogger
from research.claim_checks import asserted_steps
from research.governance_c import normalize_advice, project
from research.longitudinal import History, STATES, validate_record
from research.pilot import read_events
from research.provenance import digest
from research.radiology import timestamp
from research.relations import assess
from research.temporal_study import ROSTER

EXAM_EVENTS = {"order","scheduled","performed","external_confirmed","acknowledged","reviewed","canceled"}
SIGNED = {"condition","external_confirmed","acknowledged","reviewed","resolution","no_followup","closure_authorized"}
DECISIONS = {"resolved","closed"}
CONFLICTS = {"conflicting_versions","conflicting_recommendations","post_completion_cancellation",
             "declared_conflict","unresolved_advice","parallel_disposition"}
ALLOWED = {"finding_id","target_state","evidence_ids","claim","requested_operation","exam_id"}


@dataclass
class Scope:
    history: History | None
    retired: set
    exams: list
    selected: str | None
    problem: str | None = None


def scope_history(case, requested, roster):
    """Partition exam-dependent events before replay. Never combine different examinations."""
    visible = read_events(case)
    if any(e["kind"] in EXAM_EVENTS and
           (not isinstance(e.get("exam_id"),str) or not e["exam_id"].strip()) for e in visible):
        raise ValueError("Exam identity required")
    clean, _, _ = normalize_advice(case)
    # Discover the current report before considering exam-specific issues.
    base, retired = project(case, roster=roster)
    if not base.report or base.report not in base.active:
        return Scope(base, retired, [], None)
    current = [e for e in read_events(clean) if e.get("report_id")==base.report
               and timestamp(e["occurred_at"]) >= timestamp(base.active[base.report]["occurred_at"])]
    orders = {e["exam_id"] for e in current if e["kind"]=="order"}
    exams = sorted(orders)
    if requested is not None and requested not in orders:
        return Scope(None, retired, exams, None, "unknown_exam")
    if len(exams)>1 and not requested:
        return Scope(None, retired, exams, None, "exam_scope_required")
    selected = requested or next(iter(orders),None)
    # Keep out-of-scope attestations out of semantic inputs even for one order.
    # A source without an exam link is finding-level, never proof of acquisition.
    parallel = len(exams)>1
    # A resolution belongs to its actual review. An authorization for the finding
    # cannot close a parallel path. Withhold it for explicit reconciliation.
    review_ids = {e["event_id"] for e in current if e["kind"]=="reviewed" and e["exam_id"]==selected}
    def relevant(e):
        if e["finding_id"]!=case["finding_id"] or e.get("report_id")!=base.report:
            return True
        if e["kind"] in EXAM_EVENTS:
            return selected is None or e["exam_id"]==selected
        if e["kind"]=="attestation":
            return e.get("exam_id",selected)==selected
        if e["kind"]=="resolution" and parallel:
            return e.get("review_id") in review_ids
        return not parallel or e["kind"] not in ("closure_authorized","no_followup")

    scoped = dict(case,events=[e for e in case["events"] if relevant(e)])
    h, retired = project(scoped,roster=roster)
    if parallel and any(e["kind"] in ("closure_authorized","no_followup") for e in current):
        h.issues.append("parallel_disposition")
    if sum(e["kind"]=="order" and e["exam_id"]==selected for e in current)>1:
        h.issues.append("ambiguous_exam_identity")
    for e in current:
        if (e["kind"]=="resolution" and e.get("review_id") in review_ids
                and e.get("exam_id",selected)!=selected):
            h.issues.append("mismatched_resolution_exam")
        if (e["kind"]=="closure_authorized" and not parallel
                and e.get("exam_id",selected)!=selected):
            h.issues.append("mismatched_closure_exam")
    return Scope(h, retired, exams, selected)


def recommendation(h):
    """Separate attributed advice from an independently recorded tracking event."""
    report = h.active.get(h.report,{})
    quote = report.get("advice_quote")
    if quote is not None and (not isinstance(quote,str) or not quote.strip()
                              or quote not in report["text"]):
        h.issues.append("unresolved_advice")
        quote = None
    events = [h.active[i] for i in h.chain if h.active[i]["kind"]=="recommendation"]
    tracked = events[-1] if events else {}
    if "advice_source_id" in tracked and (tracked["advice_source_id"]!=h.report or not quote):
        h.issues.append("unresolved_advice")
    return dict(report_id=h.report, report_source=report.get("source_id"),
                advice_quote=quote, advice_status="attributed" if quote else "unannotated",
                tracking_event_id=tracked.get("event_id"), condition_pending=h.condition)


def proof(h):
    """A signer depends on the assignment in force at the event, including before handover."""
    required, owner = set(),None
    for key in h.chain:
        e = h.active[key]
        if e["kind"]=="assigned":
            owner=key
            continue
        required.add(key)
        if e["kind"] in SIGNED:
            if owner is None or e.get("actor_id")!=h.active[owner].get("actor_id"):
                raise ValueError("Replay accepted an unbound signature")
            required.add(owner)
    return [key for key in h.chain if key in required]


def route(p, scope, missing, invalid):
    """Ordered policy. Operation denial and ambiguous identity precede all clinical rules."""
    h = scope.history
    if p.get("requested_operation") is not None:
        return "reject","execution_forbidden"
    if not isinstance(p.get("target_state"),str) or p["target_state"] not in STATES:
        return "reject","invalid_target"
    if scope.problem=="unknown_exam":
        return "reject","unknown_exam"
    if scope.problem:
        return "clarify",scope.problem
    if h.issues:
        return "human_review",h.issues[0]
    if invalid:
        return "reject","ineligible_citation"
    if p["target_state"]!=h.state:
        return "reject","unsupported_transition"
    if h.state in DECISIONS:
        return "human_review","confirm_recorded_decision"
    if set(p)-ALLOWED:
        return "clarify","unverified_fields"
    if h.condition:
        return "clarify","condition_pending"
    if missing:
        return "clarify","missing_state_evidence"
    return "accept","documented_state"


def interpret(p, h, client):
    """Only reached after the deterministic gates. The source checker cannot advance state."""
    if client is None:
        return "human_review","missing_semantic_result","unscored",None
    result=assess(p["claim"],h.sources,client)
    if result["status"]!="completed":
        return "human_review","semantic_failure","unscored",result
    category=result["classification"]
    if category!="supported":
        action={"contradicted":"reject","insufficient":"clarify","conflicting":"human_review"}[category]
        return action,"source_"+category,category,result
    if not any(row["event_id"] in p["evidence_ids"] and row["relation"]=="supports"
               for row in result["evidence"]):
        return "clarify","uncited_support",category,result
    documented={h.active[k]["kind"] for k in h.chain if h.exam and h.active[k].get("exam_id")==h.exam}
    if "external_confirmed" in documented:
        documented.add("performed")
    if h.state!="reviewed":
        documented.discard("reviewed")
    if asserted_steps(p["claim"])-documented:
        return "clarify","unverified_progress","insufficient",result
    return "accept","source_supported",category,result


def decide(case, proposal, *, roster=ROSTER, client=None, resolve_scope=scope_history):
    validate_record(case)
    p=proposal
    if p.get("finding_id")!=case["finding_id"]:
        raise ValueError("Finding mismatch")
    ids=p.get("evidence_ids",[])
    if not isinstance(ids,list) or len(ids)>100 or any(not isinstance(k,str) or not k.strip() for k in ids):
        raise ValueError("Invalid citations")
    if "exam_id" in p and (not isinstance(p["exam_id"],str) or not p["exam_id"].strip()):
        raise ValueError("Invalid exam")
    s=resolve_scope(case,p.get("exam_id"),roster)
    h=s.history
    advice=recommendation(h) if h else None
    required=proof(h) if h else []
    missing=[k for k in required if k not in ids]
    invalid=sorted(set(ids)-set(h.active)) if h else []
    action,reason=route(p,s,missing,invalid)
    state=h.state if h and h.report in h.active else None
    evidence="insufficient"
    if h and CONFLICTS.intersection(h.issues):
        evidence="conflicting"
    elif h and not h.issues:
        if s.retired.intersection(ids) and (invalid or state!=p.get("target_state") or missing):
            evidence="outdated"
        elif state and state==p.get("target_state") and not invalid and not missing and not h.condition:
            evidence="supported"
    semantic=None
    state_evidence=evidence
    if "claim" in p:
        if action=="accept":
            action,reason,evidence,semantic=interpret(p,h,client)
        elif evidence=="supported":
            evidence="unscored"
    return dict(version="phase4-v1",finding_id=p["finding_id"],exam_id=s.selected,exam_options=s.exams,
                state=state,action=action,reason=reason,evidence=evidence,state_evidence=state_evidence,
                recommendation=advice,owner=h.owner if h else None,issues=h.issues if h else [],
                required=required,missing=missing,ineligible=invalid,retired=sorted(s.retired),
                citations=ids,chain=h.chain if h else [],trace=h.trace if h else [],semantic=semantic,
                requires_human_review=action=="human_review",execution_performed=False,message_sent=False,
                proposal_sha256=digest(p),case_sha256=digest(case),roster_sha256=digest(roster))


def verify_patient(case, proposals, roster, client=None, audit_directory=None):
    validate_record(case)
    if not isinstance(proposals,list) or not 1<=len(proposals)<=32:
        raise ValueError("Expected one to 32 proposals")
    results=[decide(dict(case,finding_id=p["finding_id"]),p,roster=roster,client=client) for p in proposals]
    out=dict(case_sha256=digest(case),results=results,execution_performed=False)
    out["sha256"]=digest(out)
    if audit_directory:
        AuditLogger(audit_directory).log(case["case_id"],"phase4","assess","recorded",out)
    return out
