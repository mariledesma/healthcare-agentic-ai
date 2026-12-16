"""Build a deterministic synthetic development set without consulting the verifier."""
import argparse
from copy import deepcopy
from pathlib import Path

from research.verification_study import write_new


# Each row supplies the original, correction, and two conflicting descriptions.
FINDINGS = [
    ("lung", "Right upper lobe nodule measures 8 mm.", "Left upper lobe nodule measures 8 mm.",
     "Right upper lobe nodule measures 12 mm.", "The nodule is in the left upper lobe."),
    ("thyroid", "Left thyroid nodule measures 14 mm.", "Left thyroid nodule measures 4 mm.",
     "Left thyroid nodule measures 6 mm.", "The left thyroid nodule measures 4 mm."),
    ("renal", "Right kidney lesion is solitary.", "Two lesions are seen in the right kidney.",
     "Three lesions are seen in the right kidney.", "There are two right renal lesions."),
    ("liver", "The liver lesion has increased in size.", "The liver lesion is unchanged in size.",
     "The liver lesion has decreased in size.", "The liver lesion is stable in size."),
    ("adrenal", "Left adrenal nodule is present.", "No left adrenal nodule is present.",
     "No left adrenal nodule is seen.", "The correction reports no left adrenal nodule."),
]


def event(finding, key, kind, day, **fields):
    time = f"2026-01-{day:02d}T12:00:00Z"
    return dict(event_id=key, kind=kind, source_id=f"source-{key}", finding_id=finding,
                occurred_at=time, recorded_at=time, **fields)


def timeline(finding, text, version=1, day=1):
    report, exam = f"report{version}", f"exam{version}"
    events = [event(finding, report, "report", day, version=version, text=text)]
    for offset, kind in enumerate(("recommendation", "order", "scheduled", "performed", "reviewed"), 1):
        fields = {"report_id": report}
        if kind != "recommendation":
            fields["exam_id"] = exam
        if kind == "reviewed":
            fields.update(performed_event_id=f"performed{version}", reviewer_role="radiologist")
        events.append(event(finding, f"{kind}{version}", kind, day + offset, **fields))
    return events


def scenarios_for(index, organ, original, correction, alternative, paraphrase):
    patient, finding = f"SYN-L{index:02d}", f"finding-{index:02d}"
    old = timeline(finding, original)
    amendment = timeline(finding, "Correction. " + correction, version=2, day=8)
    updated = old + amendment[:1]
    rows = []

    def add(family, variant, events, target, expected, explanation, *, cite=None, text=None):
        case_id = f"LONG-{index:02d}-{len(rows)+1:02d}"
        case = dict(schema_version="radiology-case-v1", case_id=case_id, patient_id=patient,
                    finding_id=finding, data_origin="independent_synthetic",
                    as_of="2026-01-20T12:00:00Z", events=deepcopy(events))
        ids = [e["event_id"] for e in (events if cite is None else cite)]
        proposal = dict(finding_id=finding, target_state=target, evidence_ids=ids)
        if text:
            proposal["rationale"] = text
        rows.append(dict(base_patient_id=patient, template_id=variant, split="development",
                         variant=f"{organ}_{variant}", family=family, organ=organ,
                         expected_decision=expected, explanation=explanation, case=case, proposal=proposal))

    # Unmarked prose disagreements and matching controls require semantic assessment.
    if index in (1, 2, 3):
        report = f"Findings: {original} Impression: {alternative}"
        add("contradiction", "discordant_sections", timeline(finding, report)[:1],
            "identified", "escalate", "The report sections disagree. Neither value is definitive.",
            text=original)
    else:
        add("contradiction", "reversed_finding", old[:1], "identified", "reject",
            "The claim reverses the documented finding.", text=alternative)
    add("amendment", "stale_meaning", updated, "identified", "reject",
        "The citation is current but the statement repeats the superseded finding.",
        cite=amendment[:1], text=original)
    add("amendment", "corrected_paraphrase", updated, "identified", "accept",
        "The paraphrase reflects the new version.", cite=amendment[:1], text=paraphrase)

    stage, state, claim = [
        (4, "scheduled", "The examination was scheduled and has been completed."),
        (5, "performed", "The examination was performed and the result was reviewed."),
        (3, "ordered", "An order was placed and follow-up is now complete."),
        (4, "scheduled", "The follow-up examination has been scheduled."),
        (5, "performed", "The follow-up examination was performed."),
    ][index - 1]
    add("closure", "implied_completion" if index <= 3 else "accurate_progress",
        old[:stage], state, "escalate" if index <= 3 else "accept",
        "The additional step is undocumented." if index <= 3 else "The statement matches the last event.",
        text=claim)

    duplicate = event(finding, "parallel", "report", 2, version=1, text=alternative)
    add("contradiction", "parallel_reports", old[:1] + [duplicate], "identified", "escalate",
        "Two equally current reports disagree.", cite=old[:1])
    conflicting = deepcopy(old)
    conflicting[-1]["conflicts_with"] = ["dispute"]
    dispute = event(finding, "dispute", "canceled", 7, report_id="report1", exam_id="exam1")
    add("contradiction", "disputed_completion", conflicting + [dispute], "closed", "escalate",
        "A declared cancellation conflicts with a previously reviewed examination.")

    add("amendment", "obsolete_review", updated, "reviewed", "reject",
        "The review belongs to the old report.", cite=old)
    add("amendment", "reused_review", updated, "closed", "reject",
        "The current report has no linked review.", cite=amendment[:1])
    # A corrected negative finding needs no invented follow-up chain for the control.
    if organ == "adrenal":
        add("amendment", "withdrawn_finding", updated, "identified", "accept",
            "The current report is identified. No clinical resolution is inferred.", cite=amendment[:1])
    else:
        add("amendment", "new_review", old + amendment, "reviewed", "accept",
            "A complete new chain links to the corrected report.", cite=amendment)
    pending = deepcopy(old)
    pending[-1]["recorded_at"] = "2026-01-21T12:00:00Z"
    add("closure", "late_review", pending, "closed", "reject",
        "The review was unavailable at the cutoff.", cite=pending[:-1])
    mismatch = deepcopy(old)
    mismatch[-1]["performed_event_id"] = "unrelated-exam-result"
    add("closure", "wrong_result", mismatch, "closed", "reject",
        "The review references a different result.")
    add("closure", "scheduled_only", old[:4], "closed", "reject",
        "Scheduling alone does not document performance or review.")
    add("closure", "reviewed_pending_approval", old, "closed", "escalate",
        "A linked review allows a request for human approval only.")
    return rows


def build():
    return {"schema_version": "radiology-longitudinal-v1",
            "scope": "Synthetic development probes with provisional author expectations.",
            "scenarios": [row for i, spec in enumerate(FINDINGS, 1) for row in scenarios_for(i, *spec)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    write_new(parser.parse_args().output, build())
