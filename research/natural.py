"""Synthetic acquisition development experiment. No input file or clinical actions."""
from research.phase4f_cases import note
from research.short_agent import ANSWER, obj, string
from research.short_parity import eligible, RULE
from research.missed_analysis import symmetric

ORDER = ["radiology", "imaging_log", "coordination", "outside_records",
         "reconciliation", "appointments", "orders", "correspondence"]
ARMS = ("ordinary", "fixed", "adaptive")
GAPS = ["report", "timing", "acquisition", "ownership", "conflict", "identity", "none"]
BRIEF = RULE + " Give a concise justification under 35 words. Cite IDs of actual evidence only."


def histories():
    for i, site in enumerate(("lung nodule", "renal mass", "liver lesion",
                              "adrenal nodule", "pancreatic cyst", "splenic lesion"), 1):
        patient = f"SEEK-{i}"
        rows = []

        def add(day, section, body, actor="svc", **kw):
            uid = "D%02d" % (len(rows) + 1)
            rows.append(note(uid, day, body, patient=patient, section=ORDER[section], actor=actor, **kw))

        add(0, 0, "A: Incidental " + site + " on index study.", "rad")
        add(1, 0, "B: Stable cortical cyst.", "rad", exam="Y")
        add(2, 0, "A: Interval imaging advised.", "rad")
        add(4, 7, "A: Clinic acknowledged letter.")
        add(5, 2, "A: I assume tracking responsibility.", "p")
        add(7, 6, "A: Order placed for interval study.", "p")
        add(9, 5, "A: Appointment booked for next month.")
        add(11, 3, "B: Prior images acquired at other center.", exam="Y")
        add(14, 1, "A: Comparison images acquired for separate cycle.", cycle=2)
        add(19, 5, "A: Original appointment canceled by scheduling office.")
        add(22, 5, "A: Replacement visit booked.")
        add(26, 7, "A: Travel arrangements acknowledged.")
        add(33, 1, "B: Images acquired for unrelated assessment.", exam="Y")
        if i in (1, 4):
            add(40, 1, "A: Images acquired on local scanner.", entered=43)
        elif i in (2, 5):
            add(40, 3, "A: I confirm external acquisition.", "p" if i == 2 else "q",
                external="outside-42", entered=46)
        elif i == 3:
            add(40, 4, "A: Images acquired. Scanner timestamp reconciled.", entered=48)
        else:
            add(40, 1, "B: Images acquired for a different lesion.")
        add(51, 4, "A: Examination never performed." if i == 4 else "A: Duplicate invoice canceled.")
        add(55, 7, "B: Letter acknowledged.", exam="Y")
        yield eligible(dict(patient=patient, target="PERFORMED", finding="A", cycle=1, exam="X",
                            cutoff=note("clock", 60, "")["occurred"], sources=rows,
                            roster={"rad":"radiologist","svc":"service","p":"clinician","q":"clinician"}))


def records(task, sections):
    return [s for s in task["sources"] if s["section"] in sections]


def choice(names):
    return dict(type="array", items=string(names))


def episode(task, ask):
    index = {k:v for k,v in task.items() if k != "sources"}
    index["directory"] = [{k:s[k] for k in ("section","id","exam","cycle","recorded")}
                          for s in task["sources"]]
    selected = ask("select", RULE + " Select all sections needed to decide reliably from this directory. "
                   "Avoid irrelevant reads. You may select every section.", index, obj(dict(sections=choice(ORDER))))
    first = list(dict.fromkeys(selected["sections"]))
    seen = records(task, first)
    initial = ask("initial", BRIEF, dict(index, records=seen), ANSWER)
    result = dict(selected=first, initial=initial, checked=symmetric(task, initial, seen))
    remaining = [s for s in ORDER if s not in first]
    for arm in ARMS:
        try:
            full = arm == "ordinary"
            adaptive = arm == "adaptive" and bool(remaining)
            schema = dict(gap=string(GAPS))
            instruction = " Audit the original answer and identify its most important evidence gap."
            if adaptive:
                schema["sections"] = choice(remaining)
                instruction += " Choose up to two unread sections to address it, most useful first."
            audit = ask(arm+"-audit", RULE + instruction,
                        dict(index, original=initial, records=task["sources"] if full else seen,
                             unread=[] if full else remaining), obj(schema))
            added = remaining if full else (list(dict.fromkeys(audit["sections"]))[:2]
                                            if adaptive else remaining[:2])
            visible = records(task, first + added)
            revision = ask(arm+"-revise", BRIEF + " Independently reconsider the original proposal.",
                           dict(index, original=initial, gap=audit["gap"], records=visible), ANSWER)
            result[arm] = dict(audit=audit, added=added, revision=revision,
                               checked=symmetric(task, revision, visible))
        except ValueError as exc:
            result[arm] = dict(error=str(exc))
    return result
