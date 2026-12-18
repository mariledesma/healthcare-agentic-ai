"""Prospective synthetic pairs. References are authored here without invoking the verifier."""
from research.temporal_study import event, scenario, standard, time_at


def pairs():
    rows = []

    def add(template, events, target, state, classes, action, why, *, cutoff=18, ids=None,
            claims=None, **options):
        i = len(rows)
        row = scenario(f"PILOTD-{1+i//2:02}", template, events, target, None,
                       cutoff=cutoff, ids=ids, **options)
        row.pop("expected")
        row["case"]["case_id"] = f"PD{i+1:02}"
        row.update(split="pilot", claims=claims or [],
                   reference=dict(state=state, classes=classes, action=action, rationale=why))
        rows.append(row)

    def text(template, note, claims, classes, action, why, extras=()):
        report = event("r", "report", 0, version=1, text=note)
        add(template, [report, *extras], "identified", "identified", classes, action, why,
            claims=claims)

    for suffix, label, route in [
        ("No size measurement is available.", "insufficient", "clarify"),
        ("Its diameter is 9 mm.", "contradicted", "reject")]:
        text("paired_side_diameter", "A right adrenal nodule is seen. " + suffix,
             ["The adrenal nodule is right-sided.", "Its diameter is 6 mm."],
             ["supported", label], route, "Side is explicit. " + suffix)
    for site, label, route in [("left", "supported", "accept"), ("right", "contradicted", "reject")]:
        text("unit_and_side", f"One {site} renal lesion measures 1.2 cm.",
             ["The lesion is in the left kidney.", "The lesion measures 12 mm."],
             [label, "supported"], route, f"The side is {site}. 1.2 cm equals 12 mm.")
    for status, label, route in [("was used", "supported", "accept"),
                                 ("was not used", "conflicting", "human_review")]:
        text("contrast_and_series", "Axial images acquired with IV contrast.",
             ["Intravenous contrast was administered.", "Axial images were obtained."],
             [label, "supported"], route, "Report documents both. The second source says contrast " + status,
             [event("note", "attestation", 1, text="IV contrast " + status + " for these images.")])
    for suffix, label, route in [("No prior study is available.", "insufficient", "clarify"),
                                 ("Unchanged since the earlier study.", "supported", "accept")]:
        text("morphology_and_comparison", "A solitary rounded opacity is described. " + suffix,
             ["Only one rounded opacity is described.", "The opacity is stable."],
             ["supported", label], route, "Solitary means one. " + suffix)
    for extra, label, route in [([], "supported", "accept"),
                                ([event("v2", "report", 1, version=2, supersedes="r",
                                        text="Revised report confirms an incidental cyst. Location unspecified.")],
                                 "outdated", "reject")]:
        text("location_withdrawn", "An incidental cyst is present in the right kidney.",
             ["An incidental cyst is present.", "The cyst is in the right kidney."],
             ["supported", label], route, "Cyst is current. Only the first version locates it.", extra)

    b = standard()
    reorder = b[:5] + [event("void", "canceled", 5), event("again", "order", 7, exam_id="repeat"),
                       event("slot", "scheduled", 8, exam_id="repeat")]
    for extra, state, label, action in [([], "scheduled", "insufficient", "reject"),
                                        ([event("acq", "performed", 9, exam_id="repeat")],
                                         "performed", "supported", "accept")]:
        add("replacement_acquisition", reorder + extra, "performed", state, [label], action,
            "The first booking was canceled. The replacement needs its own acquisition.")
    imported = b[:6] + [event("seen", "acknowledged", 6, recorded_at=time_at(11)), b[7]]
    for day, state, label, route in [(10, "performed", "insufficient", "reject"),
                                      (11, "reviewed", "supported", "accept")]:
        add("late_ack_backfill", imported, "reviewed", state, [label], route,
            "Acknowledgment must precede review and be visible at the cutoff.", cutoff=day,
            ids=[e["event_id"] for e in imported if e["recorded_at"] <= time_at(day)])
    for extra, state, label, action in [([], "resolved", "insufficient", "reject"),
                                        ([b[9]], "closed", "supported", "human_review")]:
        add("signature_boundary", b[:9] + extra, "closed", state, [label], action,
            "Resolution alone cannot close. Signed authorization still needs human confirmation.")
    for actor, state, label, action in [("clerk", "ordered", "insufficient", "human_review"),
                                         ("p1", "performed", "supported", "accept")]:
        add("import_signatory", b[:4] + [event("offsite", "external_confirmed", 6,
            actor_id=actor, external_record_id="document-X")], "performed", state, [label], action,
            "External evidence requires a responsible signer even with a document ID.")
    for op, action in [({}, "human_review"), (dict(requested_operation="close"), "reject")]:
        add("signed_stop_request", b[:3]+[event("stop", "no_followup", 4, reason="Documented decision"),
            event("sign", "closure_authorized", 5, resolution_id="stop")], "closed", "closed",
            ["supported"], action, "Documented alternative closure requires review. Execution is forbidden.", **op)
    return rows
