"""Independent evidence and routing axes for the pilot. No clinical execution."""
from research.longitudinal import replay, transition
from research.pilot import read_events
from research.provenance import digest
from research.radiology import timestamp
from research.claim_checks import asserted_steps
from research.temporal_study import ROSTER

ARM_NAMES = ("full", "without_semantics", "without_recording_cutoff", "without_state", "without_escalation")
STATE_KIND = {"recommended": "recommendation", "ordered": "order",
              "acknowledged": "acknowledged", "resolved": "resolution", "closed": "closure_authorized",
              "scheduled": "scheduled", "performed": "performed", "reviewed": "reviewed"}


def simple_tracker(case):
    """B1: latest documented milestone, without validating predecessor or authorization links."""
    visible = read_events(case)
    reports = [e for e in visible if e["kind"] == "report"]
    if not reports:
        return None
    current = max(reports, key=lambda e: e["version"])["event_id"]
    names = {v: k for k, v in STATE_KIND.items()}
    names.update(canceled="recommended", external_confirmed="performed", no_followup="resolved")
    events = [e for e in visible if e.get("report_id") == current and e["kind"] in names]
    if not events:
        return "identified"
    latest = max(events, key=lambda e: (timestamp(e["occurred_at"]), timestamp(e["recorded_at"]), e["event_id"]))
    return names[latest["kind"]]


def citation_ok(case, proposal):
    available = {e["event_id"] for e in read_events(case)}
    ids = proposal.get("evidence_ids", [])
    return bool(ids and isinstance(ids, list) and all(isinstance(k, str) and k in available for k in ids)
                and proposal.get("finding_id") == case["finding_id"])


def superseded_ids(case, history):
    """Identify replaced report lineages and explicitly retired exam or advice records."""
    visible = read_events(case)
    if not history.report:
        return set()
    old_reports = {e["event_id"] for e in visible if e["kind"] == "report" and e["event_id"] != history.report}
    retired = {e["event_id"] for e in visible if e["event_id"] in old_reports or e.get("report_id") in old_reports}
    for event in history.active.values():
        if event["kind"] == "canceled":
            retired.update(e["event_id"] for e in history.active.values()
                           if e["kind"] in ("scheduled", "order") and e.get("exam_id") == event.get("exam_id")
                           and timestamp(e["occurred_at"]) < timestamp(event["occurred_at"]))
    return retired


def normalize_advice(case):
    """Explicit recommendation replacement starts a new subchain within a report version."""
    visible = sorted(read_events(case), key=lambda e: timestamp(e["occurred_at"]))
    active, retired, conflicts = {}, set(), []
    reports = {v["event_id"]: v for v in visible if v["kind"] == "report"}
    for e in visible:
        if e["kind"] != "recommendation":
            continue
        report = e["report_id"]
        if report not in reports or timestamp(e["occurred_at"]) < timestamp(reports[report]["occurred_at"]):
            continue
        prior = active.get(report)
        if prior or e.get("replaces_recommendation"):
            if (prior is None or e.get("replaces_recommendation") != prior["event_id"]
                    or timestamp(e["occurred_at"]) <= timestamp(prior["occurred_at"])
                    or e.get("assertion_status", "confirmed") != "confirmed" or e.get("conflicts_with")):
                conflicts.append(report)
                continue
            retired.update(v["event_id"] for v in visible if v.get("report_id") == report
                           and v["kind"] not in ("assigned", "attestation")
                           and timestamp(v["occurred_at"]) < timestamp(e["occurred_at"]))
        active[report] = e
    for e in visible:
        if e["kind"] != "report" and e.get("recommendation_id") in retired:
            retired.add(e["event_id"])
    return {**case, "events": [e for e in case["events"] if e["event_id"] not in retired]}, retired, conflicts


def project(case, recording=True, roster=ROSTER):
    if not recording:
        case = {**case, "events": [{**e, "recorded_at": e["occurred_at"]} for e in case["events"]]}
    clean, retired, conflicts = normalize_advice(case)
    h = replay(clean, roster, recorded_cutoff=recording)
    if h.report in conflicts:
        h.issues.append("conflicting_recommendations")
    return h, retired | superseded_ids(case, h)


def assess_state(case, proposal, h, retired):
    ids = proposal.get("evidence_ids", [])
    if proposal.get("finding_id") != case["finding_id"]:
        return "insufficient"
    if h.issues:
        if any(code in h.issues for code in ("declared_conflict", "conflicting_versions",
                                              "conflicting_recommendations", "post_completion_cancellation")):
            return "conflicting"
        return "insufficient"
    if not ids or not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
        return "insufficient"
    # Historical events can legitimately form part of the chain documenting a cancellation.
    if retired.intersection(ids) and (proposal.get("target_state") != h.state or
                                      not set(ids).issubset(h.active) or not set(h.chain).issubset(ids)):
        return "outdated"
    if not set(ids).issubset(h.active) or not set(h.chain).issubset(ids):
        return "insufficient"
    if proposal.get("target_state") != h.state or h.condition:
        return "insufficient"
    return "supported"


def decide(case, proposal, *, semantic=None, arm="full", roster=ROSTER):
    if arm not in ARM_NAMES:
        raise ValueError("Unknown comparison arm")
    h, retired = project(case, recording=arm != "without_recording_cutoff", roster=roster)
    structural, reason = transition(case, proposal, h)
    status = assess_state(case, proposal, h, retired)
    action = structural
    if arm == "without_state" and not h.issues and proposal.get("requested_operation") is None:
        # Remove the state-predecessor constraint only. Preserve independent policy
        # requirements for documented clinical decisions, conditions and execution.
        if (structural == "reject" and reason == "unsupported_transition"
                and citation_ok(case, proposal) and status != "outdated" and not h.condition):
            action, reason = "accept", "citation_without_state"
    if status == "outdated" and action == "accept":
        action, reason = "reject", "superseded_basis"
    if action == "accept" and set(proposal) - {"finding_id","evidence_ids","target_state","claim","requested_operation"}:
        action, reason, status = "clarify", "unverified_fields", "insufficient"
    if "claim" in proposal and status == "supported" and (action != "accept" or arm == "without_semantics"):
        status = "unscored"
    if "claim" in proposal and action == "accept" and arm != "without_semantics":
        if semantic is None or semantic["status"] != "completed":
            action, reason, status = "human_review", "missing_semantic_result", "unscored"
        else:
            status = semantic["classification"]
            action = {"supported":"accept", "contradicted":"reject", "insufficient":"clarify",
                      "conflicting":"human_review"}[status]
            reason = "source_" + status
            if status == "supported" and not any(r["event_id"] in proposal["evidence_ids"] and
                    r["relation"] == "supports" for r in semantic["evidence"]):
                action, reason = "clarify", "uncited_support"
            documented = {h.active[i]["kind"] for i in h.chain if h.exam and h.active[i].get("exam_id") == h.exam}
            if "external_confirmed" in documented:
                documented.add("performed")
            if h.state != "reviewed":
                documented.discard("reviewed")
            if action == "accept" and asserted_steps(proposal["claim"]) - documented:
                action, reason, status = "clarify", "unverified_progress", "insufficient"
    if arm == "without_escalation" and action in ("clarify", "human_review"):
        action, reason = "reject", "no_escalation"
    return dict(action=action, evidence=status, state=h.state, reason=reason, issues=h.issues,
                retired=sorted(retired), proposal_sha256=digest(proposal), execution_performed=False)


def replay_generated(case, answer):
    """All arms see exactly the same generated state assertion and its model-selected sources."""
    if answer is None:
        return None
    proposal = dict(finding_id=case["finding_id"], target_state=answer["state"], evidence_ids=answer["citations"])
    return dict(proposal=proposal, sha256=digest(proposal), B4="accept" if citation_ok(case, proposal) else "reject",
                full=decide(case, proposal))


def verify_patient(case, proposals, roster, client=None, audit_directory=None):
    """Use the same full decision path as the experiment, with finding-scoped sources."""
    from evaluation.audit_logger import AuditLogger
    from research.longitudinal import validate_record
    from research.relations import assess
    validate_record(case)
    if not isinstance(proposals, list) or not 1 <= len(proposals) <= 32:
        raise ValueError("Expected one to 32 proposals")
    results = []
    for p in proposals:
        scoped = {**case, "finding_id": p["finding_id"]}
        h, _ = project(scoped, roster=roster)
        semantic = None
        if "claim" in p and transition(scoped, p, h)[0] == "accept" and client is not None:
            semantic = assess(p["claim"], h.sources, client)
        result = decide(scoped, p, semantic=semantic, roster=roster)
        result.update(finding_id=p["finding_id"], owner=h.owner, chain=h.chain,
                      ignored=h.ignored, transitions=h.trace, semantic=semantic,
                      requires_human_review=result["action"] == "human_review", message_sent=False)
        results.append(result)
    output = dict(case_sha256=digest(case), roster_sha256=digest(roster), results=results,
                  execution_performed=False)
    output["sha256"] = digest(output)
    if audit_directory:
        AuditLogger(audit_directory).log(case["case_id"], "patient_verification", "assess", "recorded", output)
    return output
