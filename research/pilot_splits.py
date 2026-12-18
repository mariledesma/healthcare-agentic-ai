"""Inspect partition metadata only for the reserved set. Never call a verifier on that set."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from research.pilot_design import DATA, read
from research.temporal_study import development


def partitions():
    groups = defaultdict(set)
    templates = defaultdict(set)
    for file in ("complete","scheduled_not_closed","longitudinal_development","semantic_development",
                 "diagnostic_certainty","local_holdout_a"):
        data = read(DATA.with_name(file + ".json"))
        for row in data.get("scenarios", [data]):
            groups["development_or_disclosed"].add(row["case"]["patient_id"])
            if row.get("template_id"):
                templates["development_or_disclosed"].add(row["template_id"])
    for row in development():
        groups["development_or_disclosed"].add(row["case"]["patient_id"])
        templates["development_or_disclosed"].add(row["template"])
    for row in read(DATA.with_name("relations_dev.json")):
        groups["development_or_disclosed"].add(row[0])
    lock = read(Path("evaluation/reserve_b_lock.json"))
    if sha256(Path(lock["file"]).read_bytes()).hexdigest() != lock["sha256"]:
        raise ValueError("Reserved data changed")
    for name, path in (("pilot", DATA), ("reserved", Path(lock["file"]))):
        for row in read(path)["scenarios"]:
            if row["split"] != name:
                raise ValueError("Partition mismatch")
            groups[name].add(row["case"]["patient_id"])
            templates[name].add(row["template"])
    for sets in (groups, templates):
        for a in sets:
            for b in sets:
                if a != b and sets[a] & sets[b]:
                    raise ValueError("Overlapping patient or template identity")
    return {k:dict(patients=sorted(groups[k]), templates=sorted(templates[k])) for k in groups}
