"""No inference or authorization. Verify dependencies without accessing model results."""
import json
from pathlib import Path
from hashlib import sha256
from research.primary_audit import inventory
from research.solo_reference import checked, identity, WORK
from research.provenance import digest
PUBLIC=Path("evaluation/primary_v1")
from research.short_v2 import build

FILES = ["research/"+name+".py" for name in (
    "primary_audit","solo_run","solo_agent","typed_run","wording","solo_results","solo_reference","primary_ready","primary_stats","short_v2","short_parity","typed","short_agent",
    "phase4f_design","phase4f_proof","phase4g","missed_analysis","gap_recovery","short_statistics",
    "radiology","provenance","verification_study","pilot_d","radnli_local")]
FILES += ["evaluation/short_v2/design.json","evaluation/primary_v1/audit.json",
          "evaluation/solo/rubric.md","docs/solo_sources.md",
          "docs/ichi_primary.md","llm/sonnet_budget.py","llm/pilot_transport.py","evaluation/solo/rubric_lock.json"]


def locked_inputs():
    return {p:sha256(Path(p).read_bytes()).hexdigest() for p in FILES}


def expand(labels):
    states,info=inventory()
    if set(labels)!={r["key"] for r in states}:
        raise ValueError("Missing or extra state key")
    for v in labels.values():
        if v.get("route") not in ("accept","reject","clarify","human_review") or v.get("support") not in (
                "supported","insufficient","conflicting","contradicted","outdated"):
            raise ValueError("Resolve missing or ambiguous labels before freezing")
        if (v["route"]=="accept") != (v["support"]=="supported"):
            raise ValueError("Inconsistent support and route require adjudication")
    rows = []
    for row in build():
        if not row["permutation"]:
            unit=info["links"][row["key"]]
            rows.append(dict(key=row["key"],unit=unit,cluster=info["cluster"][unit],
                             family=row["family"],patient=row["task"]["patient"],
                             intervention=row["intervention"],ratings=labels[unit]))
    return rows


def status():
    states,info=inventory()
    report=json.loads((PUBLIC/"audit.json").read_text())
    if json.loads(json.dumps(info))!={k:report[k] for k in info}:
        raise ValueError("Audit mismatch")
    checked()
    lock=WORK/"reference.lock.json"
    pending=["provider configuration and spending lock", "investigator provenance attestation"]
    if lock.exists():
        record=json.loads(lock.read_text())
        if record["identity"]!=identity() or record["hash"]!=digest(record["labels"]):
            raise ValueError("Reference lock drift")
        expand(record["labels"])
    else:
        pending.insert(0,"personal source audit and label lock")
    if (WORK/"protocol.lock.json").exists():
        from research.solo_run import guard
        guard()
        pending=[]
    return dict(status="NOT FROZEN" if pending else "LOCK VERIFIED",unique_states=len(states),clusters=len(info["components"]),
                pending=pending, candidates=locked_inputs())


if __name__=="__main__":
    print(json.dumps(status(),indent=2))
