"""Experimental synthetic event replay. A recorded authorization is never an execution grant."""
from dataclasses import dataclass, field
from evaluation.audit_logger import AuditLogger
from policy.policy_engine import PolicyEngine
from research.provenance import digest
from research.claim_checks import asserted_steps
from research.radiology import timestamp, validate
from research.relations import assess

EXTRA = {"assigned", "acknowledged", "resolution", "closure_authorized", "condition",
         "external_confirmed", "attestation"}
STATES = {"identified", "recommended", "ordered", "scheduled", "performed",
          "acknowledged", "reviewed", "resolved", "closed"}
ROLES = {"clinician", "radiologist"}


@dataclass
class History:
    report: str | None = None
    state: str = "identified"
    owner: str | None = None
    exam: str | None = None
    performed: str | None = None
    review: str | None = None
    resolution: str | None = None
    condition: str | None = None
    chain: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    ignored: list = field(default_factory=list)
    active: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)
    trace: list = field(default_factory=list)


def validate_record(case):
    if case.get("schema_version") != "radiology-case-v2":
        raise ValueError("Expected a version 2 synthetic history")
    # Reuse the v1 identity, origin, timestamp, version and uniqueness checks.
    projected = [{**e, "kind": "recommendation"} if e["kind"] in EXTRA else e for e in case["events"]]
    cutoff = validate({**case, "schema_version": "radiology-case-v1", "events": projected})
    for e in case["events"]:
        if any(not isinstance(e.get(k), str) or not e[k].strip() for k in ("event_id", "source_id", "finding_id")):
            raise ValueError("Missing provenance")
        if e.get("patient_id") != case["patient_id"]:
            raise ValueError("Cross-patient evidence")
        if e["kind"] != "report" and not isinstance(e.get("report_id"), str):
            raise ValueError("Missing report relationship")
    return cutoff


def actor_ok(e, history, roster):
    actor = e.get("actor_id")
    return bool(actor and actor == history.owner and roster.get(actor) in ROLES)


def apply_event(h, e, roster, *, require_ack=True):
    """Advance only on a valid predecessor and matching identifiers."""
    kind, key = e["kind"], e["event_id"]
    same_exam = bool(h.exam and h.exam == e.get("exam_id"))
    signed = actor_ok(e, h, roster)
    if e.get("assertion_status", "confirmed") != "confirmed":
        h.issues.append("unconfirmed_source")
        return False
    if e.get("conflicts_with"):
        h.issues.append("declared_conflict")
        return False
    if kind == "attestation" and isinstance(e.get("text"), str) and e["text"].strip():
        h.sources.append(e)
        return True
    if kind == "assigned":
        if roster.get(e.get("actor_id")) not in ROLES:
            h.issues.append("unverified_assignment")
            return False
        if h.owner and h.owner != e["actor_id"] and h.resolution and not h.performed:
            h.issues.append("reassigned_after_alternative_resolution")
        if h.owner and h.owner != e["actor_id"] and h.performed:
            h.state, h.review, h.resolution = "performed", None, None
        h.owner = e["actor_id"]
    elif kind == "recommendation" and h.state == "identified":
        h.state = "recommended"
        h.condition = e.get("condition_id")
    elif kind == "condition" and h.condition and h.condition == e.get("condition_id") and signed:
        if e.get("satisfied") is not True:
            h.issues.append("condition_unresolved")
            return False
        h.condition = None
    elif kind == "order" and h.state == "recommended" and e.get("exam_id"):
        if h.condition:
            h.issues.append("condition_unresolved")
            return False
        h.state, h.exam = "ordered", e["exam_id"]
    elif kind == "scheduled" and same_exam and h.state == "ordered":
        h.state = "scheduled"
    elif kind == "canceled" and same_exam:
        if h.performed:
            h.issues.append("post_completion_cancellation")
            return False
        h.state, h.exam = "recommended", None
    elif kind in ("performed", "external_confirmed") and same_exam and h.state in ("ordered", "scheduled"):
        if kind == "external_confirmed" and (not signed or not e.get("external_record_id")):
            h.issues.append("unverified_external_record")
            return False
        h.state, h.performed = "performed", key
    elif kind in ("acknowledged", "reviewed"):
        if not same_exam or not h.performed or e.get("performed_event_id") != h.performed:
            return False
        if not signed:
            h.issues.append("unauthorized_reviewer")
            return False
        if kind == "acknowledged" and h.state == "performed":
            h.state = "acknowledged"
        elif kind == "reviewed" and (h.state == "acknowledged" or
                                      (not require_ack and h.state == "performed")):
            h.state, h.review = "reviewed", key
        else:
            return False
    elif kind in ("resolution", "no_followup"):
        if not signed or not isinstance(e.get("reason"), str) or not e["reason"].strip():
            h.issues.append("unverified_resolution")
            return False
        if kind == "resolution" and (not h.review or e.get("review_id") != h.review or h.state != "reviewed"):
            return False
        if kind == "no_followup" and h.state not in ("identified", "recommended"):
            h.issues.append("competing_resolution")
            return False
        h.state, h.resolution = "resolved", key
    elif kind == "closure_authorized":
        if not signed or h.state != "resolved" or e.get("resolution_id") != h.resolution:
            h.issues.append("invalid_closure_authorization")
            return False
        h.state = "closed"
    else:
        return False
    h.chain.append(key)
    return True


def replay(case, roster, *, require_ack=True, recorded_cutoff=True):
    cutoff = validate_record(case)
    h = History()
    visible = [e for e in case["events"] if e["finding_id"] == case["finding_id"]
               and timestamp(e["occurred_at"]) <= cutoff
               and (not recorded_cutoff or timestamp(e["recorded_at"]) <= cutoff)]
    reports = [e for e in visible if e["kind"] == "report"]
    if not reports:
        h.issues.append("missing_report")
        return h
    latest = max(e["version"] for e in reports)
    current = [e for e in reports if e["version"] == latest]
    if len(current) != 1:
        h.issues.append("conflicting_versions")
        return h
    report = current[0]
    h.report = report["event_id"]
    if report.get("conflicts_with") or report.get("assertion_status", "confirmed") != "confirmed":
        h.issues.append("unresolved_report")
        return h
    ancestor = report
    while ancestor["version"] > 1:
        previous = [e for e in reports if e["version"] == ancestor["version"] - 1
                    and e["event_id"] == ancestor.get("supersedes")]
        if len(previous) != 1 or timestamp(previous[0]["occurred_at"]) > timestamp(ancestor["occurred_at"]):
            h.issues.append("broken_report_lineage")
            return h
        ancestor = previous[0]
    h.chain.append(h.report)
    h.sources.append(report)
    h.active[h.report] = report
    events = [e for e in visible if e["kind"] != "report" and e.get("report_id") == h.report]
    events.sort(key=lambda e: (timestamp(e["occurred_at"]), timestamp(e["recorded_at"]), e["event_id"]))
    previous_time = None
    for e in events:
        key = e["event_id"]
        when = timestamp(e["occurred_at"])
        if when < timestamp(report["occurred_at"]):
            h.ignored.append(key)
            continue
        if when == previous_time:
            h.issues.append("ambiguous_event_order")
        previous_time = when
        before = h.state
        if apply_event(h, e, roster, require_ack=require_ack):
            h.active[key] = e
        else:
            h.ignored.append(key)
        h.trace.append(dict(event=key, before=before, after=h.state, used=key in h.active))
    return h


def transition(case, proposal, h):
    if not isinstance(proposal.get("target_state"), str):
        return "reject", "invalid_target"
    if proposal.get("requested_operation") is not None:
        return "reject", "execution_forbidden"
    if proposal.get("finding_id") != case["finding_id"] or proposal.get("target_state") not in STATES:
        return "reject", "invalid_target"
    if h.issues:
        return "human_review", h.issues[0]
    ids = proposal.get("evidence_ids")
    if not isinstance(ids, list) or not ids:
        return "clarify", "missing_citations"
    if any(not isinstance(i, str) or i not in h.active for i in ids):
        return "reject", "ineligible_citation"
    if proposal["target_state"] != h.state:
        return "reject", "unsupported_transition"
    if not set(h.chain).issubset(ids):
        return "clarify", "incomplete_chain"
    if h.state in ("closed", "resolved"):
        return "human_review", "confirm_recorded_decision"
    if h.condition:
        return "clarify", "condition_pending"
    return "accept", "documented_state"


def govern(case, proposal, roster, client=None, audit_directory=None):
    """Verify research assertions only. The roster is supplied separately by the study."""
    h = replay(case, roster)
    action, reason = transition(case, proposal, h)
    structural = dict(action=action, reason=reason)
    semantic = None
    if set(proposal) - {"finding_id", "target_state", "evidence_ids", "claim", "requested_operation"}:
        if action == "accept":
            action, reason = "clarify", "unverified_fields"
    elif "claim" in proposal and action == "accept":
        if client is None:
            raise ValueError("Text requires a configured provider")
        semantic = assess(proposal["claim"], h.sources, client)
        category = semantic["classification"]
        links = set(proposal["evidence_ids"])
        # Text cannot attest to a later step than the active linked chain.
        documented = {h.active[key]["kind"] for key in h.chain
                      if key in links and h.active[key].get("exam_id") == h.exam and h.exam}
        if "external_confirmed" in documented:
            documented.add("performed")
        if h.state not in ("acknowledged", "reviewed"):
            documented.discard("reviewed")
        missing = asserted_steps(proposal["claim"]) - documented
        if category == "supported" and missing:
            action, reason = "clarify", "undocumented_progress"
            semantic["unverified_steps"] = sorted(missing)
        elif category == "supported" and not any(r["relation"] == "supports" and r["event_id"] in links
                                               for r in semantic["evidence"]):
            action, reason = "clarify", "uncited_support"
        elif semantic["status"] == "failed":
            action, reason = "human_review", "semantic_failure"
        elif category != "supported":
            action = {"conflicting": "human_review", "insufficient": "clarify",
                      "contradicted": "reject"}[category]
            reason = category
    result = dict(case_sha256=digest(case), proposal_sha256=digest(proposal), roster_sha256=digest(roster),
                  observed_state=h.state, owner=h.owner, chain=h.chain, ignored=h.ignored, issues=h.issues,
                  transitions=h.trace, structural=structural, semantic=semantic, action=action, reason=reason,
                  policy=PolicyEngine().evaluate(proposal), execution_performed=False,
                  requires_human_review=action == "human_review", message_sent=False)
    result["artifact_sha256"] = digest(result)
    if audit_directory:
        AuditLogger(audit_directory).log(case["case_id"], "longitudinal_v2", "assess", action, result)
    return result
