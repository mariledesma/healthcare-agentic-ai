"""Research-only longitudinal verification. No reference labels, execution tools or network."""
from collections import Counter
import re
from research.claim_checks import AMBIGUOUS, asserted_steps, attributes
from research.contradictions import UNCERTAIN, certainty_conflicts
from research.governance_c import normalize_advice, project
from research.phase4 import EXAM_EVENTS, Scope, decide, scope_history
from research.pilot import read_events
from research.pilot_design import CLASSES
from research.provenance import digest
from research.radiology import timestamp
from research.relations import GAP
from research.temporal_study import ROSTER


def sequential(events):
    """Return ordered exam identities only for provably nonoverlapping episodes."""
    orders = sorted((e for e in events if e["kind"] == "order"),
                    key=lambda e: timestamp(e["occurred_at"]))
    ids = [e["exam_id"] for e in orders]
    if len(orders) < 2 or len(set(ids)) != len(ids):
        return []
    for order, following in zip(orders, orders[1:]):
        episode = [e for e in events if e["kind"] in EXAM_EVENTS and e["exam_id"] == order["exam_id"]]
        cancellations = [e for e in episode if e["kind"] == "canceled"]
        if len(cancellations) != 1:
            return []
        end = timestamp(cancellations[0]["occurred_at"])
        start = timestamp(order["occurred_at"])
        if not start < end < timestamp(following["occurred_at"]):
            return []
        for e in episode:
            if e.get("conflicts_with") or e.get("assertion_status", "confirmed") != "confirmed":
                return []
            if e["kind"] not in {"order", "scheduled", "canceled"}:
                return []
            if e["kind"] == "scheduled" and not start < timestamp(e["occurred_at"]) < end:
                return []
    return ids


def resolve(case, requested, roster):
    original = scope_history(case, requested, roster)
    clean, _, _ = normalize_advice(case)
    history, retired = project(case, roster=roster)
    if history.report not in history.active or original.problem == "unknown_exam":
        return original
    visible = read_events(clean)
    start = timestamp(history.active[history.report]["occurred_at"])
    current = [e for e in visible if e.get("report_id") == history.report
               and timestamp(e["occurred_at"]) >= start]
    sequence = sequential(current)
    scope = original
    if sequence:
        if requested and requested != sequence[-1]:
            return Scope(None, retired, sequence, None, "unknown_exam")
        # Replay the entire chain. Retain the cancellation as proof and exclude old notes.
        selected = sequence[-1]
        scoped = dict(case, events=[e for e in case["events"]
                                   if e["kind"] != "attestation" or e.get("exam_id", selected) == selected])
        h, retired = project(scoped, roster=roster)
        if any(e["event_id"] not in h.active for e in current if e["kind"] in EXAM_EVENTS):
            h.issues.append("inconsistent_sequence")
        if any(e.get("exam_id", selected) != selected for e in current
               if e["kind"] in {"resolution", "closure_authorized", "no_followup"}):
            h.issues.append("mismatched_disposition_exam")
        scope = Scope(h, retired, sequence, selected)
    h = scope.history
    if h is None:
        return scope
    # A unique newest document does not resolve an unmerged fork in its ancestry.
    versions = Counter(e["version"] for e in visible if e["kind"] == "report")
    if any(n > 1 for n in versions.values()):
        h.issues.append("conflicting_versions")
    advice = [e for e in current if e["kind"] == "recommendation"]
    if len(advice) == 1:
        active = advice[0]
        for order in current:
            if order["kind"] != "order" or order["exam_id"] != scope.selected:
                continue
            if (active.get("replaces_recommendation") or "recommendation_id" in order) and (
                    order.get("recommendation_id") != active["event_id"]):
                h.issues.append("unbound_recommendation")
    return scope


def verify_state(case, proposal, *, client=None, roster=ROSTER):
    result = decide(case, proposal, roster=roster, client=client, resolve_scope=resolve)
    # A retired slot can be required historical proof of a reset. A complete
    # reset chain does not itself make a new unsupported milestone outdated.
    if (result["state_evidence"] == "outdated" and not result["ineligible"]
            and not result["missing"] and result["reason"] == "unsupported_transition"
            and set(result["retired"]).intersection(result["citations"]).issubset(result["required"])):
        result["state_evidence"] = result["evidence"] = "insufficient"
    result["version"] = "phase4b-v1"
    return result


ABSENCE = re.compile(
    r"\b(?:no (?:[\w-]+ ){0,5}(?:measurement|documentation|result|exam|study|record|report|evidence)"
    r"(?:s)? (?:(?:is|was) )?(?:available|provided|recorded|documented)|"
    r"(?:not|never) (?:measured|assessed|documented|reported|recorded))\b", re.I)


def gap(text):
    return bool(GAP.search(text) or ABSENCE.search(text))


def check_atom(text, judgment, scope):
    """Veto incomplete provenance and bounded attribute conflicts. No general entailment claim."""
    h = scope.history
    ids = set(judgment["citations"])
    raw = judgment["evidence"]
    if raw not in CLASSES or not isinstance(text, str) or not text.strip():
        raise ValueError("Invalid atomic assertion")
    sources = {e["event_id"]: e for e in h.sources}
    current = ids.intersection(sources)
    result = dict(claim=text, reported=raw, citations=sorted(ids))

    def verdict(label, reason):
        return dict(result, classification=label, reason=reason)

    if ids - sources.keys() - scope.retired:
        return verdict("insufficient", "unknown_source")
    if raw == "conflicting":
        return verdict(raw if current else "unscored", "reported_conflict")
    if ids & scope.retired and not current:
        # Staleness is a property of the cited basis, not proof that the fact was false.
        return verdict("outdated", "retired_basis")
    if raw == "outdated" and not ids & scope.retired:
        return verdict("insufficient", "no_retired_basis")
    if raw == "supported" and ids & scope.retired:
        return verdict("unscored", "mixed_version_basis")
    if raw in {"supported", "contradicted"} and not current:
        return verdict("insufficient", "missing_source")
    if raw == "supported" and set(sources) - current:
        return verdict("unscored", "unexamined_counterevidence")
    if raw in {"supported", "contradicted"}:
        # Explicit point attributes only. Avoid treating uncertain language as a denial.
        for field, expected in attributes(text).items():
            if field not in ("size_mm", "side", "trend", "count") or len(expected) != 1:
                continue
            observed = set()
            for source in sources.values():
                if not (UNCERTAIN.search(source["text"]) or AMBIGUOUS.search(source["text"])):
                    observed.update(attributes(source["text"]).get(field, ()))
            if len(observed) > 1:
                return verdict("unscored", "ambiguous_attribute")
            if observed and observed != expected and not (AMBIGUOUS.search(text) or UNCERTAIN.search(text)):
                return verdict("contradicted", "incompatible_" + field)
            if not observed and any(gap(s["text"]) for s in sources.values()):
                return verdict("insufficient", "attribute_gap")
        if raw == "contradicted" and all(gap(sources[i]["text"]) for i in current):
            return verdict("insufficient", "gap_requires_explicit_opposition")
    if raw == "supported":
        if all(gap(sources[i]["text"]) for i in current) and not any(
                v == attributes(sources[i]["text"]).get(k)
                for k, v in attributes(text).items() for i in current):
            return verdict("insufficient", "support_requires_observation")
        claim = dict(text=text, claim_id="atom", evidence_ids=sorted(current))
        flags = certainty_conflicts([claim], list(sources.values()))
        if flags:
            return verdict(flags[0]["verdict"], flags[0]["reason"])
        documented = {h.active[k]["kind"] for k in h.chain if h.exam and h.active[k].get("exam_id") == h.exam}
        if "external_confirmed" in documented:
            documented.add("performed")
        if h.state != "reviewed":
            documented.discard("reviewed")
        if asserted_steps(text) - documented:
            return verdict("insufficient", "unverified_progress")
    return verdict(raw, "retained_model_interpretation")


def verify_candidate(case, proposal, claims, answer, *, ablate=None):
    """Score a supplied target independently of the generated state. Never execute."""
    if claims and "claim" in proposal:
        raise ValueError("Use a single claim representation")
    if ablate not in (None, "semantics", "recording", "state", "escalation"):
        raise ValueError("Unknown ablation")
    if ablate == "recording":
        case = dict(case, events=[dict(e, recorded_at=e["occurred_at"]) for e in case["events"]])
    gate = verify_state(case, proposal)
    route = gate["action"]
    labels = [gate["state_evidence"]]
    checks = []
    if ablate == "state" and gate["reason"] == "unsupported_transition" and not gate["missing"]:
        route = "accept"
    if claims and ablate != "semantics":
        if len(claims) != 2:
            raise ValueError("Expected a pair of text propositions")
        scope = resolve(case, proposal.get("exam_id"), ROSTER)
        if scope.history and scope.history.sources and answer is not None and not scope.history.issues:
            checks = [check_atom(text, answer[key], scope)
                      for text, key in zip(claims, ("first", "second"), strict=True)]
        labels = [a["classification"] for a in checks] or ["unscored"] * len(claims)
        if route == "accept":
            if {"conflicting", "unscored"}.intersection(labels):
                route = "human_review"
            elif {"contradicted", "outdated"}.intersection(labels):
                route = "reject"
            elif "insufficient" in labels:
                route = "clarify"
    elif claims:
        labels = ["unscored"] * len(claims)
    if ablate == "escalation" and route in ("human_review", "clarify"):
        route = "reject"
    return dict(action=route, classes=labels, checks=checks, gate=gate, ablation=ablate,
                requires_human_review=route == "human_review", execution_performed=False,
                answer_sha256=digest(answer), claims_sha256=digest(claims))


def consult(case, proposal, claims, client, audit_directory=None):
    """One local or injected structured generation. No user-supplied model verdicts."""
    from evaluation.audit_logger import AuditLogger
    from llm.llm_client import ModelError
    from research.pilot_d import tasks, validate_output
    if not isinstance(claims, list) or len(claims) not in (0, 2) or any(
            not isinstance(c, str) or not c.strip() or len(c) > 1000 for c in claims):
        raise ValueError("Provide zero or two atomic claims")
    if "claim" in proposal:
        raise ValueError("Use the separate claims array")
    # Validate origin, patient identity and scope before any model access.
    initial = verify_state(case, proposal)
    answer = None
    status = "policy_only"
    if initial["reason"] != "execution_forbidden":
        _, args = next(tasks([dict(case=case, proposal=proposal, claims=claims)]))
        try:
            generated = client.generate_json(*args)
            validate_output(generated, args[-1])
            answer, status = generated, "valid"
        except (ModelError, ValueError):
            status = "invalid_or_failed"
    outcome = verify_candidate(case, proposal, claims, answer)
    result = dict(candidate=outcome, generation_status=status, answer=answer,
                  execution_performed=False, message_sent=False)
    if answer is not None:
        result["generated_state"] = verify_state(case, dict(finding_id=case["finding_id"],
            target_state=answer["state"], evidence_ids=answer["citations"]))
    result["sha256"] = digest(result)
    if audit_directory:
        AuditLogger(audit_directory).log(case["case_id"], "phase4b", "assess", "recorded", result)
    return result
