"""Local-only collection. One response per synthetic development scenario."""
from pathlib import Path
from research.pilot_d import PROTOCOL, collect_one, local_client, read, tasks, write_new
from research.provenance import digest
from research.temporal_study import event, scenario, standard, time_at

DATA = Path("data/radiology/phase4c_development.json")
PROMPT = Path("prompts/phase4c.txt")
ROOT = Path("results/radiology/phase4c")


def examples():
    rows = []

    def add(name, events, classes, route, why, claims=(), *, cutoff=16, target="identified",
            state="identified", ids=None):
        n = len(rows)
        row = scenario(f"DEV4C-{n//2+1:02}", name, events, target, None, cutoff=cutoff, ids=ids)
        row.pop("expected")
        row["case"]["case_id"] = f"D4C{n+1:02}"
        rows.append(dict(row, claims=list(claims),
                         reference=dict(state=state, action=route, classes=classes, rationale=why)))

    def report(text):
        return event("r", "report", 0, version=1, text=text)

    for plane, second, route in [("obtained", "supported", "accept"),
                                  ("not obtained", "conflicting", "human_review")]:
        add("plane_dispute", [report("Sagittal images were acquired with contrast."),
            event("log", "attestation", 1, text=f"Sagittal images were {plane}.")],
            ["supported", second], route, "The log concerns the image plane only.",
            ["Contrast was used.", "Sagittal images were obtained."])
    for suffix, label, route in [("No earlier study is available.", "insufficient", "clarify"),
                                 ("Size is unchanged.", "supported", "accept")]:
        add("measurement_with_comparator", [report("A solitary nodule measures 0.8 cm. " + suffix)],
            ["supported", label], route, "The current size is 8 mm. " + suffix,
            ["The nodule measures 8 mm.", "The nodule is stable."])
    for detail, label in [("Side unspecified.", "outdated"), ("The lesion is left-sided.", "contradicted")]:
        add("lineage_correction", [report("An incidental right lesion is seen."),
            event("rev", "report", 3, version=2, supersedes="r",
                  text="The incidental lesion is present. " + detail)],
            ["supported",label], "reject", "Existence persists. " + detail,
            ["An incidental lesion is present.", "The lesion is right-sided."], ids=["rev"])
    for cutoff, state, label, action in [(8, "ordered", "insufficient", "reject"),
                                         (10, "performed", "supported", "accept")]:
        events = standard()[:4] + [event("outside", "external_confirmed", 5,
                                   external_record_id="record-71", recorded_at=time_at(10))]
        add("dated_offsite_import", events, [label], action,
            "The signed document is sufficient for acquisition only when recorded.",
            cutoff=cutoff, state=state, target="performed",
            ids=[e["event_id"] for e in events if e["recorded_at"] <= time_at(cutoff)])
    for day, state, label, action in [(11, "closed", "supported", "human_review"),
                                      (12, "identified", "outdated", "reject")]:
        events = standard() + [event("update", "report", 10, version=2, supersedes="r",
                                   text="New follow-up advice.", recorded_at=time_at(12))]
        add("delayed_postclosure_revision", events, [label], action,
            "The revision invalidates the prior closure chain when it becomes visible.",
            cutoff=day, state=state, target="closed", ids=[e["event_id"] for e in standard()])
    for stamp, label in [(7, "supported"), (11, "insufficient")]:
        events = standard()
        events[7]["recorded_at"] = time_at(stamp)
        add("signature_snapshot", events, [label], "human_review",
            "Closure remains a documented event. Its proof must have been available at signing.",
            state="closed", target="closed")
    return rows


def request(row):
    key, (_, payload, name, schema) = next(tasks([row]))
    return key, (PROMPT.read_text(), payload, name, schema)


def manifest():
    rows = examples()
    groups = list(read(Path("evaluation/pilot_c/partitions.json")).values()) + [read(PROTOCOL)]
    previous = read(Path("data/radiology/phase4_development.json"))["scenarios"]
    groups.append(dict(patients=[r["case"]["patient_id"] for r in previous],
                       templates=[r["template"] for r in previous]))
    for r in rows:
        if any(r["case"]["patient_id"] in g["patients"] or r["template"] in g["templates"] for g in groups):
            raise ValueError("Development split overlap")
    return dict(scenarios=rows, tasks={key:digest(args) for key,args in map(request,rows)},
                model=read(PROTOCOL)["providers"]["local"], limit=512, attempts=1,
                scope="Provisional synthetic development controls. No clinical validation.")


if __name__ == "__main__":
    frozen = read(DATA)
    if frozen != manifest():
        raise ValueError("Local protocol drift")
    client = local_client(read(PROTOCOL))
    for key, args in map(request, frozen["scenarios"]):
        collect_one(client, key, args, ROOT/"local")
