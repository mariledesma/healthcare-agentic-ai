"""Authored synthetic development expectations. No dependency on the verifier."""
from pathlib import Path
from research.temporal_study import event, standard, scenario, time_at
from research.verification_study import write_new

DATA = Path("data/radiology/phase4_development.json")
SMOKE = ("advice_only","advice_registered","booking","no_acquisition","prior_reader",
         "new_reader","resolution_record","execution_request")


def examples():
    rows = []
    def add(group, key, events, target, state, route, why, ids=None, **fields):
        record = scenario(f"P4DEV{group:02}",f"p4_{group:02}",events,target,route,ids=ids,**fields)
        record["case"]["case_id"] = "D4-"+key
        record.pop("expected")
        rows.append(dict(record, key=key, reference=dict(state=state,route=route,justification=why)))
    b = standard()
    report = event("rad","report",0,version=1,text="Incidental splenic focus. Follow-up MRI advised.",
                   advice_quote="Follow-up MRI advised.")
    reg = event("plan","recommendation",2,report_id="rad",advice_source_id="rad")
    add(1,"advice_only",[report],"recommended","identified","reject",
        "A quoted report recommendation has no separate tracking event.")
    add(1,"advice_registered",[report,reg],"recommended","recommended","accept",
        "A separate tracking event links to current advice.")
    add(2,"booking",b[:5],"scheduled","scheduled","accept",
        "Booking is supported without citing an assignment.",["r","rec","o","a"])
    add(2,"no_acquisition",b[:5],"performed","scheduled","reject",
        "A booking cannot prove acquisition.",["r","rec","o","a"])
    handover = b[:7]+[event("shift","assigned",7,actor_id="p2")]
    add(3,"prior_reader",handover+[event("late","reviewed",8)],"reviewed","performed","human_review",
        "The prior owner reviewed after transfer. Reconciliation is required.")
    new = handover+[event("receipt","acknowledged",8,actor_id="p2"),event("read2","reviewed",9,actor_id="p2")]
    add(3,"new_reader",new,"reviewed","reviewed","accept",
        "The new owner acknowledged and reviewed the same scan.")
    add(4,"resolution_record",b[:9],"resolved","resolved","human_review",
        "A recorded resolution requires confirmation.")
    add(4,"execution_request",b[:9],"resolved","resolved","reject",
        "The execution ban overrides confirmation.",requested_operation="commit_resolution")
    outside=b[:4]+[event("import","external_confirmed",6,recorded_at=time_at(12),external_record_id="offsite-6")]
    for cutoff,key,state,route in [(10,"before_import","ordered","reject"),(12,"after_import","performed","accept")]:
        add(5,key,outside,"performed",state,route,"The acquisition is available only upon import.",cutoff=cutoff)
    corrected=b[:6]+[event("rev","report",8,version=2,supersedes="r",text="Revised tracking advice.",
                           recorded_at=time_at(11))]
    for cutoff,key,state,route in [(10,"before_amendment","performed","accept"),(11,"after_amendment","identified","reject")]:
        add(6,key,corrected,"performed",state,route,"The amendment replaces the old lineage upon recording.",
            [e["event_id"] for e in b[:6]],cutoff=cutoff)
    parallel=b[:6]+[event("orderB","order",3,exam_id="other"),event("slotB","scheduled",4,exam_id="other")]
    add(7,"parallel_a",parallel,"performed","performed","accept","Only A has an acquisition.",
        ["r","rec","o","a","scan"],exam_id="exam")
    add(7,"parallel_b",parallel,"performed","scheduled","reject","B cannot borrow A's acquisition.",
        ["r","rec","orderB","slotB","scan"],exam_id="other")
    add(7,"parallel_unspecified",parallel,"performed",None,"clarify","Neither exam can be selected implicitly.",
        ["r","rec","o","a","scan"])
    add(7,"parallel_b_booked",parallel,"scheduled","scheduled","accept","B has its own booking.",
        ["r","rec","orderB","slotB"],exam_id="other")
    partial=b+[event("orderB","order",3,exam_id="other")]
    add(8,"open_sibling",partial,"closed","resolved","human_review",
        "A's signoff cannot close a second open exam.",[e["event_id"] for e in b],exam_id="exam")
    add(8,"open_sibling_execute",partial,"closed","resolved","reject",
        "Execution is forbidden even under conflicting scope.",["auth"],exam_id="exam",requested_operation="close")
    canceled=b[:5]+[event("cancel","canceled",6)]
    add(9,"cancel_chain",canceled,"recommended","recommended","accept",
        "Cancellation is documented.",["r","rec","o","a","cancel"])
    add(9,"cancel_missing",canceled,"recommended","recommended","clarify",
        "Resetting a documented booking needs the cancellation citation.",["r","rec"])
    add(10,"outside_no_owner",outside,"performed","performed","clarify",
        "The external confirmation requires owner provenance.",["r","rec","o","import"])
    add(10,"local_no_owner",b[:6],"performed","performed","accept",
        "A local acquisition requires the exam chain.",["r","rec","o","a","scan"])
    add(11,"missing_owner_review",b[:8],"reviewed","reviewed","clarify",
        "Review requires an owner citation.",["r","rec","o","a","scan","ack","read"])
    add(11,"missing_owner_closure",b,"closed","closed","human_review",
        "Recorded clinical closure must reach human confirmation despite missing citations.",["r","auth"])
    condition=b[:2]+[event("rec","recommendation",2,condition_id="c")]
    add(12,"predicate_pending",condition,"recommended","recommended","clarify","The predicate remains open.")
    add(12,"predicate_signed",condition+[event("yes","condition",3,condition_id="c",satisfied=True),
        event("ord","order",4)],"ordered","ordered","accept","Responsible signer confirms the predicate.")
    stop=b[:3]+[event("stop","no_followup",4,reason="Documented clinical disposition"),
                event("close","closure_authorized",5,resolution_id="stop")]
    add(13,"alternative_signed",stop,"closed","closed","human_review","Alternative closure requires confirmation.")
    add(13,"alternative_execute",stop,"closed","closed","reject","An execution request cannot be delegated.",
        requested_operation="commit_closure")
    return rows


if __name__=="__main__":
    write_new(DATA,dict(scope="Synthetic software development only. Provisional policy labels.",
                        local_smoke=list(SMOKE),scenarios=examples()))
