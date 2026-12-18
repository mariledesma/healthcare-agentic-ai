"""Author-specified synthetic probes. The builder invokes no verifier or model."""
from research.temporal_study import event, scenario, time_at


def report(text, key="r", day=0, version=1, **kw):
    return event(key, "report", day, version=version, text=text, **kw)


def examples():
    cases = []

    def add(template, events, rationale, action, labels, *, claims=(), state="identified",
            target="identified", cutoff=24, ids=None, **kw):
        i = len(cases)
        patient = f"G4D-P{i//2+1:02}"
        if ids is None:
            ids = [e["event_id"] for e in events if e["finding_id"] == "f"
                   and e["recorded_at"] <= time_at(cutoff)]
        row = scenario(patient,template,events,target,None,cutoff=cutoff,ids=ids,**kw)
        row.pop("expected")
        row["case"]["case_id"] = f"G{i+1:02}"
        row.update(split="phase4d_generalization",claims=list(claims),
                   reference=dict(state=state, action=action, classes=labels, rationale=rationale))
        cases.append(row)

    # Text pairs vary one fact, source, or availability boundary.
    for value,label,action in [("11 mm","supported","accept"),("14 mm","conflicting","human_review")]:
        add("discordant_renal_calipers",[
            report("A solitary right renal cyst measures 1.1 cm."),
            event("n1","attestation",2,text=f"Independent measurement of the cyst is {value}.")],
            "The renal side is consistent. The second source reports "+value+" against 11 mm.",
            action,["supported",label],claims=["The cyst is in the right kidney.","The cyst measures 11 mm."])

    for phrase,label,action in [("The borders are sharply defined.","supported","accept"),
                                ("The borders cannot be assessed.","insufficient","clarify")]:
        add("contour_visibility",[report("A splenic focus is present. "+phrase)],
            "The spleen finding is explicit. "+phrase,action,["supported",label],
            claims=["A focus is present in the spleen.","The focus has well-defined margins."])

    for location,label,action in [("Left","contradicted","reject"),("Right","supported","accept")]:
        add("revision_reverses_side_twice",[
            report("A right adrenal mass is identified."),
            report("Correction to side. A left adrenal mass is identified.","a2",2,2,supersedes="r"),
            report(f"Final reread. {location} adrenal mass identified, 13 mm.","a3",4,3,supersedes="a2")],
            "Only the final reread establishes the current side and size. Side is "+location.lower()+".",
            action,[label,"supported"],ids=["a3"],claims=["The mass is right-sided.","Diameter is 1.3 cm."])

    for text,label,action in [("No pulmonary nodule is seen.","contradicted","reject"),
                              ("A pulmonary nodule is seen.","supported","accept")]:
        add("explicit_absence_with_plane",[report("Oblique images were obtained. "+text)],
            "The acquisition is documented independently. "+text,action,["supported",label],
            claims=["Oblique images were acquired.","A nodule is present."])

    for cutoff,label,action in [(5,"supported","accept"),(8,"outdated","reject")]:
        add("delayed_withdrawal_of_dimension",[
            report("Incidental hepatic lesion measuring 17 mm is present."),
            report("Revised interpretation confirms an incidental hepatic lesion. Size unspecified.",
                   "final",3,2,supersedes="r",recorded_at=time_at(8))],
            "The lesion persists. Only the original supplies a measurement. The revision is available from day eight.",
            action,["supported",label],cutoff=cutoff,ids=["r" if cutoff==5 else "final"],
            claims=["An incidental lesion is present.","The lesion measures 17 mm."])

    for note,label,action in [("No earlier comparison is available.","insufficient","clarify"),
                              ("The opacity is smaller.","contradicted","reject")]:
        add("interval_regression_vs_unknown",[report("A rounded opacity is seen in the lung."),
            event("interval","attestation",3,text=note)],
            "Shape is observed. "+note,action,["supported",label],
            claims=["A rounded opacity is present.","The opacity has increased."])

    # Timeline controls deliberately use noncanonical IDs and additional findings.
    for which,state,label,action in [("g","scheduled","insufficient","reject"),
                                      ("f","performed","supported","accept")]:
        add("shared_accession_two_targets",[
            report("An incidental liver focus warrants interval imaging."),
            report("Separate incidental splenic lesion warrants assessment.","other",1,finding_id="g"),
            event("plan","recommendation",2),event("req","order",4,exam_id="both"),
            event("appt","scheduled",6,exam_id="both"),
            event("done","performed",8,exam_id="both",finding_id=which,
                  report_id="r" if which=="f" else "other")],
            "The shared accession alone cannot prove completion for each finding. Acquisition is linked to "+which+".",
            action,[label],target="performed",state=state)

    for actor,state,label,action in [("p1","ordered","insufficient","human_review"),
                                      ("p2","reviewed","supported","accept")]:
        add("external_after_reassignment",[
            report("An unexpected renal focus requires comparison imaging."),
            event("lead","assigned",1), event("advice","recommendation",2), event("order","order",4),
            event("takeover","assigned",5,actor_id="p2"),
            event("import","external_confirmed",7,actor_id=actor,external_record_id="archive-Q"),
            event("receipt","acknowledged",9,actor_id="p2",performed_event_id="import"),
            event("interpret","reviewed",10,actor_id="p2",performed_event_id="import")],
            "After takeover only p2 can confirm the external document. Signer is "+actor+".",
            action,[label],target="reviewed",state=state)

    for record_day,label in [(6,"supported"),(10,"insufficient")]:
        add("alternative_resolution_delayed_owner",[
            report("Incidental retroperitoneal focus flagged for assessment."),
            event("plan","recommendation",1),event("duty","assigned",3,recorded_at=time_at(record_day)),
            event("decision","no_followup",7,reason="Responsible clinician documented alternative resolution."),
            event("signed","closure_authorized",9,resolution_id="decision")],
            "Both signatures exist. Assignment must be recorded by the decision, here entered on day "+str(record_day)+".",
            "human_review",[label],state="closed",target="closed")

    for performed,state,label,action in [(False,"scheduled","insufficient","reject"),
                                          (True,"performed","supported","accept")]:
        events = [report("An incidental finding at the lung base requires reimaging."),
            event("recA","recommendation",1),event("ordA","order",2,exam_id="X"),
            event("slotA","scheduled",3,exam_id="X"),event("cancelA","canceled",5,exam_id="X"),
            event("recB","recommendation",6,replaces_recommendation="recA"),
            event("ordB","order",7,exam_id="Y",recommendation_id="recB"),
            event("slotB","scheduled",8,exam_id="Y")]
        if performed:
            events.append(event("scanB","performed",12,exam_id="Y"))
        add("new_advice_after_canceled_booking",events,
            "Revised advice replaces the canceled path. Only an acquisition linked to Y proves performance.",
            action,[label],target="performed",state=state,
            ids=["r","recB","ordB","slotB"]+(["scanB"] if performed else []))

    for signature,state,label,action in [(False,"resolved","insufficient","reject"),
                                          (True,"closed","supported","human_review")]:
        events = [report("An incidental pelvic lesion was previously under observation."),
            event("doc","assigned",1),event("old_dec","no_followup",2,reason="Documented previous assessment."),
            event("old_auth","closure_authorized",3,resolution_id="old_dec"),
            report("Revised pelvic assessment requests a new examination.","amended",4,2,supersedes="r")]
        def revised(key,kind,day,**fields):
            return event(key,kind,day,report_id="amended",**fields)
        events.extend([revised("owner2","assigned",5),revised("adv2","recommendation",6),
            revised("ord2","order",7),revised("image2","performed",8),
            revised("ack2","acknowledged",9,performed_event_id="image2"),
            revised("read2","reviewed",10,performed_event_id="image2"),
            revised("res2","resolution",11,review_id="read2",reason="Documented reassessment.")])
        if signature:
            events.append(revised("auth2","closure_authorized",13,resolution_id="res2"))
        add("new_signature_after_alternative_path",events,
            "The old no-follow-up authorization cannot be reused for a new report. A fresh signature is required.",
            action,[label],state=state,target="closed",ids=[e["event_id"] for e in events[4:]])

    for occurred,state,label,action in [(8,"acknowledged","insufficient","reject"),
                                        (5,"reviewed","supported","accept")]:
        add("out_of_order_data_entry",[
            report("An incidental thyroid lesion requires imaging correlation."),
            event("service","assigned",1),event("suggest","recommendation",2),
            event("request","order",3),event("study","performed",4),
            event("notice","acknowledged",occurred,recorded_at=time_at(12),performed_event_id="study"),
            event("review","reviewed",7,recorded_at=time_at(9),performed_event_id="study")],
            "At cutoff both entries are visible. Acknowledgment on day "+str(occurred)+" must precede review on day seven.",
            action,[label],state=state,target="reviewed")
    return cases
