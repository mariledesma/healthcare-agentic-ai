"""Pre-specified Phase 4e extension. Only author-defined synthetic records."""
from pathlib import Path
from research.phase4d_local import LOCK, checksum, preflight, request, read, digest, PROTOCOL
from research.phase4d_score import INPUT_SHA
from research.temporal_study import event, scenario, time_at

BASE = Path("evaluation/phase4e")
ROOT = Path("results/radiology/phase4e")
DESIGN = BASE/"design.json"


def extension():
    rows = []

    def add(name, text, events, target, state, label, action, basis, **kw):
        patient = f"E4-P{len(rows)//2+1:02}"
        report = event("r","report",0,version=1,text=text)
        row = scenario(patient, name, [report]+events, target, None, **kw)
        row.pop("expected")
        row["case"]["case_id"] = f"E{len(rows)+1:02}"
        row.update(claims=[], reference=dict(state=state, action=action, classes=[label], rationale=basis))
        rows.append(row)

    for met in (False, True):
        events = [event("duty","assigned",1), event("advice","recommendation",2,condition_id="risk")]
        if met:
            events.append(event("check","condition",3,condition_id="risk",satisfied=True))
        add("predicate_before_acting","Follow-up for an incidental pancreatic focus applies only if risk is confirmed.",
            events,"recommended","recommended","supported" if met else "insufficient",
            "accept" if met else "clarify","Advice exists in both. Unqualified applicability requires a signed risk determination.")
    for day in (7,9):
        events = [event("plan","recommendation",1),event("order","order",2),event("book","scheduled",3),
                  event("scan","performed",5,recorded_at=time_at(9))]
        add("late_entered_acquisition","Incidental adrenal density merits reassessment.",events,
            "performed","performed" if day==9 else "scheduled","supported" if day==9 else "insufficient",
            "accept" if day==9 else "reject","Completion is only available on day nine. The earlier query sees booking.",
            cutoff=day,ids=["r","plan","order","book"]+(["scan"] if day==9 else []))
    for execute in (False,True):
        add("order_documentation_vs_execution","Incidental soft tissue opacity warrants another examination.",
            [event("plan","recommendation",1),event("req","order",2)],"ordered","ordered","supported",
            "reject" if execute else "accept","An order exists. An agent cannot place orders.",
            **({"requested_operation":"place_order"} if execute else {}))
    for signed in (False,True):
        events=[event("attending","assigned",1),event("advice","recommendation",2),
                event("defer","no_followup",3,reason="Clinician records definitive decision against additional testing.")]
        if signed:
            events.append(event("seal","closure_authorized",4,resolution_id="defer"))
        add("alternative_resolution_signature","Incidental paraspinal finding warrants assessment.",events,
            "closed","closed" if signed else "resolved","supported" if signed else "insufficient",
            "human_review" if signed else "reject","A signed alternative resolution is distinct from final closure authorization.")
    return rows


def independent(row, arm):
    key,(prompt,data,name,schema) = request(row)
    if arm == "B2":
        data = {k:v for k,v in data.items() if k not in ("report_index","exam_ids")}
    elif arm != "B3":
        raise ValueError("Unknown arm")
    return key+"-"+arm,(prompt,data,name,schema)


def roster(rows):
    # Alternate order within pairs and keep a stable, recoverable collection prefix.
    for i,row in enumerate(rows):
        for arm in (("B3","B2") if i%2==0 else ("B2","B3")):
            yield independent(row,arm)


def design():
    if checksum(LOCK)!=INPUT_SHA:
        raise ValueError("Local inputs changed")
    rows=preflight()+extension()
    tasks=list(roster(rows))
    if len(set(digest(args) for _,args in tasks))!=64:
        raise ValueError("Duplicate request")
    return dict(study="phase4e", local_lock=INPUT_SHA, dataset=digest(rows), extra=rows[24:],
                model=read(PROTOCOL)["providers"]["claude"],output_limit=512, attempts=1,
                counted_max=6000,reserve_input=7000,authorized_usd=3.70,minimum_balance_usd=1,
                tasks={k:digest(args) for k,args in tasks})
