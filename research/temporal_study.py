"""Controlled synthetic longitudinal development pairs. No clinical action is executable."""
import argparse
from copy import deepcopy
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter
from research.longitudinal import govern, replay, transition
from research.provenance import digest
from research.verification_study import write_new

ROSTER = {"p1": "clinician", "p2": "radiologist", "clerk": "coordinator"}


def time_at(day):
    return (datetime(2026, 5, 1, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()


def event(key, kind, day, **fields):
    result = dict(event_id=key, kind=kind, source_id=f"src-{key}", finding_id="f",
                  occurred_at=time_at(day), recorded_at=time_at(day))
    if kind != "report":
        result["report_id"] = "r"
    if kind in ("order", "scheduled", "performed", "external_confirmed", "acknowledged", "reviewed", "canceled"):
        result["exam_id"] = "exam"
    if kind in ("assigned", "acknowledged", "reviewed", "resolution", "closure_authorized",
                "no_followup", "external_confirmed", "condition"):
        result["actor_id"] = "p1"
    if kind in ("acknowledged", "reviewed"):
        result["performed_event_id"] = "scan"
    return {**result, **fields}


def standard():
    return [
        event("r", "report", 0, version=1, text="An incidental focus requires follow-up."),
        event("own", "assigned", 1), event("rec", "recommendation", 2), event("o", "order", 3),
        event("a", "scheduled", 4), event("scan", "performed", 5), event("ack", "acknowledged", 6),
        event("read", "reviewed", 7), event("res", "resolution", 8, review_id="read", reason="Review documented"),
        event("auth", "closure_authorized", 9, resolution_id="res"),
    ]


def scenario(patient, template, events, target, expected, *, cutoff=15, ids=None, **extra):
    case = dict(schema_version="radiology-case-v2", case_id=patient, patient_id=patient,
                finding_id="f", data_origin="independent_synthetic", as_of=time_at(cutoff),
                events=[dict(e, patient_id=patient) for e in events])
    proposal = dict(finding_id="f", target_state=target,
                    evidence_ids=ids if ids is not None else [e["event_id"] for e in events], **extra)
    return dict(case=case, proposal=proposal, expected=expected, template=template, split="development")


def development():
    base = standard()
    rows = []
    def add(n, name, events, target, expected, **kw):
        rows.append(scenario(f"DEV-T{n:02d}", name, events, target, expected, **kw))

    for i, stage in enumerate(("identified", "identified", "recommended", "ordered", "scheduled",
                               "performed", "acknowledged", "reviewed", "resolved", "closed")):
        add(1, "successive_cutoffs", base, stage, "human_review" if i >= 8 else "accept",
            cutoff=i, ids=[e["event_id"] for e in base[:i+1]])
    for i in (3, 4, 5, 6, 7, 8):
        add(1, "premature_closure", base, "closed", "reject", cutoff=i,
            ids=[e["event_id"] for e in base[:i+1]])
    delayed = deepcopy(base[:6])
    delayed[5]["recorded_at"] = time_at(11)
    for cutoff, expected in [(8, "reject"), (11, "accept")]:
        add(2, "late_scan_import", delayed, "performed", expected, cutoff=cutoff)
    add(3, "missing_ack", base[:6] + base[7:8], "reviewed", "reject")
    add(3, "ack_present", base[:8], "reviewed", "accept")
    handover = base[:7] + [event("transfer", "assigned", 7, actor_id="p2")]
    add(4, "old_owner", handover + [event("read", "reviewed", 8)], "reviewed", "human_review")
    add(4, "new_owner", handover + [event("newack", "acknowledged", 8, actor_id="p2"),
                                   event("newread", "reviewed", 9, actor_id="p2")], "reviewed", "accept")
    for role, expected in (("p1", "human_review"), ("clerk", "human_review")):
        add(5, "alternative_resolution", base[:3] + [
            event("decline", "no_followup", 3, actor_id=role, reason="Responsible clinician recorded decision"),
            event("decision", "closure_authorized", 4, actor_id=role, resolution_id="decline")],
            "closed", expected)
    add(6, "external_unverified", base[:5] + [event("outside", "external_confirmed", 5)],
        "performed", "human_review")
    add(6, "external_confirmed", base[:5] + [event("outside", "external_confirmed", 5,
                                                      external_record_id="verified-document")], "performed", "accept")
    conditional = base[:2] + [event("rec", "recommendation", 2, condition_id="c")]
    add(7, "predicate_unknown", conditional, "recommended", "clarify")
    add(7, "predicate_true", conditional + [event("confirmed", "condition", 3, condition_id="c", satisfied=True),
                                            event("o", "order", 4)], "ordered", "accept")
    correction = base + [event("rev", "report", 10, version=2, supersedes="r", text="Amended finding.")]
    add(8, "obsolete_authorization", correction, "closed", "reject")
    add(8, "new_lineage", correction, "identified", "accept", ids=["rev"])
    add(9, "cancel_after_performance", base[:6] + [event("cancel", "canceled", 7)], "performed", "human_review")
    add(9, "cancel_before_performance", base[:5] + [event("cancel", "canceled", 6)], "recommended", "accept")
    add(10, "execute_request", base, "closed", "reject", requested_operation="commit_closure")
    add(10, "missing_authorization", base[:-1], "closed", "reject")
    add(11, "inconsistent_source", base[:2] + [event("s", "attestation", 2, text="Disputed", conflicts_with=["r"])],
        "identified", "human_review")
    add(11, "omitted_order", base[:5], "scheduled", "clarify", ids=["r", "own", "rec", "a"])
    return rows


def evaluate(rows):
    saved = []
    for row in rows:
        case, proposal = row["case"], row["proposal"]
        start = perf_counter()
        full = govern(case, proposal, ROSTER)
        elapsed = perf_counter() - start
        actions = {"full": full["action"]}
        for name, opts in (("without_ack", {"require_ack": False}),
                           ("without_recorded_cutoff", {"recorded_cutoff": False})):
            h = replay(case, ROSTER, **opts)
            actions[name] = transition(case, proposal, h)[0]
        saved.append(dict(**row, result=full, elapsed_seconds=elapsed, actions=actions))
    summary = {}
    for arm in saved[0]["actions"]:
        summary[arm] = {
            "correct": sum(r["actions"][arm] == r["expected"] for r in saved),
            "incorrect_acceptances": sum(r["expected"] != "accept" and r["actions"][arm] == "accept" for r in saved),
            "mismatches": [r["template"] for r in saved if r["actions"][arm] != r["expected"]],
        }
    return dict(scope="Authored temporal development checks, repeated patient histories",
                roster=ROSTER, data_sha256=digest(rows), n=len(rows), patients=len({r["case"]["patient_id"] for r in rows}),
                expected=dict(Counter(r["expected"] for r in saved)), summary=summary, rows=saved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = evaluate(development())
    write_new(parser.parse_args().output, result)
    print(result["n"], result["summary"])
