"""Synthetic development only. One principal assertion per record."""
from research.phase4f_cases import note
from research.phase4f_proof import KINDS, ASSERTIONS
from research.phase4g import decision
from research.short_agent import obj, string
from research.short_parity import eligible

PAIRS = [
    ("renal mass", "Images acquired.", "The technologist obtained the requested image series today."),
    ("liver lesion", "Examination not performed.", "Patient left before a single image could be obtained."),
    ("adrenal nodule", "Uncertain whether imaging was performed.", "The interval scan may have taken place. No confirmation available."),
    ("lung opacity", "Images acquired.", "On review of last week's interval study, I confirm the requested images were obtained then."),
    ("pancreatic cyst", "Images acquired.", "The only series we captured was for the target cyst.")
]
EXTRACT = """Classify each source's principal event. Return one row per source, exact ID, finding prefix,
and the entire body verbatim as quote. Use DOCUMENTED for an index finding, RECOMMENDED for advice,
PERFORMED for an acquisition assertion including negation or uncertainty. Distinguish scheduling,
review and acquisition. Use unknown for hedged occurrence, no for explicit negation and yes for
affirmation. Preserve other findings. Never infer an event from missing documentation."""
SCHEMA = obj(dict(events=dict(type="array", items=obj(dict(
    id=string(), finding=string(), kind=string(KINDS), assertion=string(ASSERTIONS), quote=string())))))


def charts():
    for i, (site, direct, variant) in enumerate(PAIRS, 1):
        patient = f"TEXT-{i}"
        for suffix, statement in (("a",direct), ("b",variant)):
            def doc(key, day, section, body, **kw):
                return note(key, day, body, patient=patient, section=section, **kw)
            src = [doc("r",0,"report","A: Incidental "+site+".",actor="rad"),
                   doc("a",2,"report","A: Interval imaging advised.",actor="rad"),
                   doc("s",4,"booking","A: Appointment scheduled."),
                   doc("y",7,"log","B: Images acquired.",exam="Y"),
                   doc("x",9,"log","A: "+statement,entered=16 if i==4 else 10)]
            if i == 5:
                src.append(doc("n",11,"correction","A: Examination never performed." if suffix=="a"
                               else "A: No images were taken for this cyst."))
            yield patient+suffix, eligible(dict(patient=patient, finding="A", exam="X", cycle=1,
                cutoff=note("clock",20,"")["occurred"],target="PERFORMED",
                roster={"rad":"radiologist","svc":"service"}, sources=src))


def reconstruct(task, response):
    view = eligible(task)
    docs = {s["id"]:s for s in view["sources"]}
    events = []
    for event in response["events"]:
        source = docs.pop(event["id"], None)
        if (not source or event["quote"] != source["body"] or
                event["finding"] != source["body"].partition(":")[0]):
            raise ValueError("Source, finding or quotation mismatch")
        # Actor, version, time, patient, exam, cycle and explicit links always come from the source.
        events.append(dict(source, **{k:event[k] for k in ("quote","kind","assertion","finding")}))
    if docs:
        raise ValueError("Incomplete reconstruction")
    return dict(events=events, verdict=decision(view,events))
