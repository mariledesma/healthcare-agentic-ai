"""Author references for synthetic narrative assertions. No model, gate or clinical corpus."""
from research.temporal_study import time_at


def note(key, day, text, *, entered=None, actor="svc", version=1, exam="X", cycle=1, **links):
    return dict(id=key,occurred=time_at(day),recorded=time_at(day if entered is None else entered),
                actor=actor,version=version,exam=exam,cycle=cycle,body=text,**links)


def examples():
    rows=[]
    def pair(family,target,variants):
        patient=f"NAR-{len(rows)//2+1:03}"
        for items,label,route,witness,basis in variants:
            sources,events=[],[]
            for doc,kind,assertion,finding in items:
                sources.append(dict(doc,patient=patient))
                events.append(dict(id=doc["id"],kind=kind,assertion=assertion,finding=finding))
            rows.append(dict(key=f"N{len(rows)+1:02}",family=family,patient=patient,
                task=dict(patient=patient,finding="A",cycle=1,exam="X",target=target,cutoff=time_at(20),
                          roster={"p":"clinician","q":"clinician","svc":"service","rad":"radiologist"},
                          sources=sources),reference=dict(events=events,label=label,action=route,
                                                        witness=witness.split(),basis=basis)))
    def e(key,day,text,kind,assertion="yes",finding="A",**fields):
        return note(key,day,text,**fields),kind,assertion,finding
    def report(text):
        return e("d",0,"A: "+text,"DOCUMENTED",actor="rad")
    def advice(day=2):
        return e("a",day,"A: Interval imaging is advised.","RECOMMENDED",actor="rad")
    def owner(day=1,**kw):
        return e("b",day,"A: I assume responsibility for tracking.","ASSIGNED",actor="p",**kw)
    def scan(day=5,**kw):
        return e("x",day,"A: Images were acquired.","PERFORMED",**kw)
    def review(day=6,**kw):
        return e("v",day,"A: I reviewed the examination result.","REVIEWED",actor="p",link="x",**kw)
    def close():
        return e("s",9,"A: I signed final case closure.","CLOSED",actor="p",link="z")
    def resolved():
        return e("z",8,"A: Review establishes clinical resolution.","RESOLVED",actor="p",link="v")
    def ok(events,ids,why):
        return events,"supported","accept",ids,why
    def gap(events,ids,why):
        return events,"insufficient","reject",ids,why
    def refer(events,ids,why):
        return events,"supported","human_review",ids,why

    h=[report("Renal cortical focus."),advice()]
    slot=e("t",4,"A: Visit booked for next week.","SCHEDULED")
    pair("booking_or_acquisition","PERFORMED",[
        gap(h+[slot],"a t","Booking does not attest acquisition."),
        ok(h+[scan()],"a x","Acquisition is independent of booking.")])
    h=[report("Apical opacity."),owner(),advice(),scan()]
    pair("reading_or_acquisition","REVIEWED",[
        gap(h,"x","There is no result review."),
        ok(h+[review()],"b x v","The responsible reader links the acquired exam.")])
    h=[report("Pelvic mass."),advice()]
    pair("pathology_polarity","MALIGNANT",[
        (h+[e("p",4,"A: Histology is still pending.","MALIGNANT","unknown")],"insufficient","clarify","p","A pending result cannot settle the claim."),
        (h+[e("p",4,"A: Histology found no malignancy.","MALIGNANT","no")],"contradicted","reject","p","The pathology explicitly rules out malignancy.")])
    h=[report("Pulmonary density."),advice()]
    amendment=e("u",6,"A: Signed replacement interpretation. Density remains visible.","DOCUMENTED",actor="rad",version=2,replaces="d")
    pair("retired_advice","RECOMMENDED",[
        ok(h,"a","Current advice is explicit."),
        (h+[amendment],"outdated","reject","a u","The full replacement does not repeat advice.")])
    h=[report("Hepatic cyst."),advice()]
    pair("same_accession_other_finding","PERFORMED",[
        ok(h+[scan()],"a x","Exam is linked to A."),
        gap(h+[e("x",5,"B: Images were acquired.","PERFORMED",finding="B")],"a","Same accession for B cannot establish A.")])
    h=[report("Adrenal focus.")]
    pair("predicate_qualifier","RECOMMENDED",[
        ok(h+[advice()],"a","Advice applies without qualification."),
        (h+[e("a",2,"A: Repeat imaging only if risk is confirmed.","RECOMMENDED","conditional")],
         "insufficient","clarify","a","Risk confirmation is undocumented.")])
    h=[report("Paraspinal opacity."),owner(),advice(),
       e("z",7,"A: I elect no further tests because prior stability suffices.","ALTERNATIVE",actor="p")]
    pair("decision_requires_separate_signature","CLOSED",[
        gap(h,"z","The decision alone lacks closure authorization."),
        refer(h+[close()],"b z s","A reasoned clinician decision and separate authorization require confirmation.")])
    h=[report("Splenic density."),advice(4)]
    pair("preexisting_examination","PERFORMED",[
        gap(h+[scan(3)],"a x","Earlier exam cannot fulfill later advice."),
        ok(h+[scan(5)],"a x","The linked examination follows advice.")])
    h=[report("Thyroid focus."),owner(),advice(),scan(),review(),resolved(),close()]
    pair("assignment_at_signature","CLOSED",[
        refer(h,"b x v z s","Prerequisites were recorded at both decisions."),
        ([h[0],owner(entered=10)]+h[2:],"insufficient","human_review","b z s","Owner evidence arrived after both signatures.")])
    h=[report("Bosniak follow-up entry."),advice()]
    pair("lexical_equivalence","PERFORMED",[
        ok(h+[scan()],"a x","Acquisition is explicit."),
        ok(h+[e("x",5,"A: The study was carried out in full.","PERFORMED")],"a x","Equivalent acquisition paraphrase.")])
    h=[report("Cavitary finding."),owner(),advice(),scan(),review()]
    pair("source_permutation","REVIEWED",[
        ok(h,"b x v","Linked result review follows the scan."),
        ok(h[::-1],"b x v","Document order does not change occurrence.")])
    h=[report("Subpleural focus."),advice(),scan()]
    pair("opposing_acquisition_records","PERFORMED",[
        ok(h,"a x","A positive acquisition record is visible."),
        (h+[e("n",6,"A: The examination was never performed.","PERFORMED","no")],
         "conflicting","human_review","x n","Two current assertions disagree about this exam.")])
    h=[report("Pancreatic tail finding."),advice(),slot,e("c",5,"A: The booking was canceled.","CANCELED",link="t")]
    pair("replacement_slot","SCHEDULED",[
        gap(h,"t c","Cancellation retires that slot."),
        ok(h+[e("j",6,"A: A replacement slot has been booked.","SCHEDULED")],"j","A distinct new appointment remains active.")])
    h=[report("Basal nodule."),advice(),e("o",3,"A: The imaging order was placed.","ORDERED")]
    pair("surveillance_cycle","PERFORMED",[
        ok(h+[scan()],"a x","The acquisition belongs to this surveillance cycle."),
        gap(h+[scan(cycle=2)],"a","A different cycle cannot discharge this obligation.")])
    h=[report("Right retroperitoneal density."),owner(),advice()]
    pair("external_signature","PERFORMED",[
        (h+[e("x",5,"A: I confirm outside acquisition.","PERFORMED",actor="q",external="f-82")],
         "insufficient","human_review","b x","The signer is not the responsible clinician."),
        ok(h+[e("x",5,"A: I confirm outside acquisition.","PERFORMED",actor="p",external="f-82")],"b a x","The owner verifies the outside record.")])
    h=[report("Mediastinal density."),advice(),e("k",3,"A: I acknowledge the advice.","ACKNOWLEDGED",actor="p",link="a")]
    pair("acknowledgment_is_not_assignment","ASSIGNED",[
        gap(h,"k","Acknowledging advice does not assign responsibility."),
        ok(h+[owner(4)],"b","A separate ownership statement is available.")])
    h=[report("Upper abdominal focus."),owner(),advice(),scan(),review(),resolved(),close()]
    pair("optional_booking_late","CLOSED",[
        refer(h,"b x v z s","Performance is independently established."),
        refer(h+[e("t",4,"A: Appointment was booked.","SCHEDULED",entered=12)],"b x v z s","Optional scheduling does not authorize the decision.")])
    h=[report("Left hilar opacity."),advice(),e("o",3,"A: Follow-up requested by signed order.","ORDERED")]
    pair("different_exam","PERFORMED",[
        gap(h+[scan(exam="Y")],"a","The Y study does not belong to the X obligation."),
        ok(h+[scan()],"a x","The matching X acquisition follows advice.")])
    return rows
