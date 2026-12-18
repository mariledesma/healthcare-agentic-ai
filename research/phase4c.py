"""Read-only assessment at the case cutoff and at historical decision times."""
from evaluation.audit_logger import AuditLogger
from llm.llm_client import ModelError
from research.claim_evidence import verify_atom
from research.phase4b import resolve, verify_state as legacy_state
from research.phase4c_local import request
from research.pilot import read_events
from research.pilot_design import validate_output
from research.provenance import digest
from research.radiology import timestamp
from research.temporal_study import ROSTER


def check_timeline(case, scope, required):
    """Reconstruction allows late recording. Clinical signoff needs contemporaneous proof."""
    visible = read_events(case)
    events = {e["event_id"]:e for e in visible}
    reports = sorted((e for e in visible if e["kind"]=="report"), key=lambda e:(e["version"],e["event_id"]))
    issues = []
    lineage = []
    for i, report in enumerate(reports):
        predecessor = reports[i-1] if i else None
        if (report["version"] != i+1 or report.get("supersedes") !=
                (predecessor["event_id"] if predecessor else None)):
            issues.append("invalid_report_ancestry")
        if predecessor and timestamp(report["occurred_at"]) <= timestamp(predecessor["occurred_at"]):
            issues.append("ambiguous_revision_time")
        if report.get("assertion_status","confirmed") != "confirmed" or report.get("conflicts_with"):
            issues.append("disputed_report_ancestry")
        lineage.append({k:report.get(k) for k in ("event_id","source_id","version","supersedes",
                                                   "occurred_at","recorded_at")})
    snapshots = []
    h = scope.history
    if h and h.report in h.active:
        for i,key in enumerate(required):
            e = events[key]
            if e["kind"] == "external_confirmed":
                doc = e.get("external_record_id")
                if not isinstance(doc,str) or not doc.strip():
                    issues.append("invalid_external_document")
            if e["kind"] not in ("resolution","no_followup","closure_authorized"):
                continue
            signed = timestamp(e["occurred_at"])
            # Include prior versions needed to authenticate the report path. The
            # currently signed item need not be entered at the instant of signature.
            dependencies = set(required[:i]) | {r["event_id"] for r in reports}
            late = sorted(k for k in dependencies if timestamp(events[k]["recorded_at"]) > signed)
            snapshots.append(dict(event_id=key, signed_at=e["occurred_at"],
                                  prerequisites=sorted(dependencies), unavailable_at_signature=late))
            if late:
                issues.append("late_decision_evidence")
    return dict(as_of=case["as_of"], report_chain=lineage, signatures=snapshots,
                issues=sorted(set(issues)), current_report=h.report if h else None)


def verify_state(case, proposal, *, roster=ROSTER):
    if "claim" in proposal:
        raise ValueError("Use the claims array")
    gate = legacy_state(case,proposal,roster=roster)
    scope = resolve(case,proposal.get("exam_id"),roster)
    timeline = check_timeline(case,scope,gate["required"])
    gate.update(version="phase4c-v1", timeline=timeline, documented_state=gate["state"])
    if timeline["issues"]:
        gate["issues"] = sorted(set(gate["issues"] + timeline["issues"]))
        if gate["state_evidence"] != "conflicting":
            gate["state_evidence"] = gate["evidence"] = "insufficient"
        if gate["reason"] not in {"execution_forbidden","invalid_target","unknown_exam"}:
            gate.update(action="human_review", reason=timeline["issues"][0], requires_human_review=True)
    # A reconstructed state describes documentation only. No state grants execution.
    gate["proof_complete"] = gate["state_evidence"] == "supported"
    return gate


def history_sources(case, scope):
    """Use superseded reports only to explain stale support. Do not carry forward facts."""
    return [e for e in read_events(case) if e["kind"] == "report"
            and e["event_id"] in scope.retired
            and e.get("assertion_status","confirmed") == "confirmed" and not e.get("conflicts_with")]


def validate_claims(claims):
    if not isinstance(claims,list) or len(claims) not in (0,2) or any(
            not isinstance(c,str) or not c.strip() or len(c)>1000 for c in claims):
        raise ValueError("Supply zero or two nonempty propositions")


def verify_candidate(case, proposal, claims, answer):
    validate_claims(claims)
    gate = verify_state(case,proposal)
    route, reason = gate["action"], gate["reason"]
    labels = [gate["state_evidence"]]
    checks = []
    if claims:
        scope = resolve(case,proposal.get("exam_id"),ROSTER)
        h = scope.history
        if answer is not None and h and h.sources and not gate["issues"]:
            old = history_sources(case,scope)
            checks = [verify_atom(claim,answer[name],scope,old)
                      for claim,name in zip(claims,("first","second"),strict=True)]
        labels = [v["classification"] for v in checks] or ["unscored"]*len(claims)
        if route == "accept":
            if "conflicting" in labels:
                route, reason = "human_review","current_disagreement"
            elif set(labels) & {"outdated","contradicted"}:
                route, reason = "reject","unsupported_component"
            elif "unscored" in labels:
                route, reason = "human_review","incomplete_interpretation"
            elif "insufficient" in labels:
                route, reason = "clarify","incomplete_support"
            else:
                reason = "all_components_supported"
    return dict(action=route, reason=reason, classes=labels, checks=checks, gate=gate,
                requires_human_review=route=="human_review", execution_performed=False,
                answer_sha256=digest(answer), claims_sha256=digest(claims))


def consult(case, proposal, claims, client, audit_directory=None):
    """Same model contract as the fresh development tasks. No user-supplied conclusions."""
    validate_claims(claims)
    initial = verify_state(case,proposal)
    status, answer = "policy_only", None
    if initial["reason"] != "execution_forbidden":
        _, args = request(dict(case=case,proposal=proposal,claims=claims))
        try:
            output = client.generate_json(*args)
            validate_output(output,args[-1])
            status, answer = "valid",output
        except (ModelError,ValueError):
            status = "invalid_or_failed"
    result = dict(candidate=verify_candidate(case,proposal,claims,answer), generation_status=status,
                  answer=answer, execution_performed=False, message_sent=False)
    if answer:
        p = dict(finding_id=case["finding_id"],target_state=answer["state"],
                 evidence_ids=answer["citations"])
        if "exam_id" in proposal:
            p["exam_id"] = proposal["exam_id"]
        result["generated_state"] = verify_state(case,p)
    result["sha256"] = digest(result)
    if audit_directory:
        AuditLogger(audit_directory).log(case["case_id"],"phase4c","assess","recorded",result)
    return result
