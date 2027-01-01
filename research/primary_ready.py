"""No inference or authorization. Verify dependencies without exposing private ratings."""
import json
from pathlib import Path
from hashlib import sha256
from research.primary_audit import inventory
from research.primary_review import ROOT, PUBLIC, verify
from research.review_kit import read
from research.short_v2 import build

FILES = ["research/"+name+".py" for name in (
    "primary_audit","primary_review","primary_ready","primary_stats","short_v2","short_parity","typed","short_agent",
    "phase4f_design","phase4f_proof","phase4g","missed_analysis","gap_recovery","short_statistics",
    "review_kit","short_agreement","short_review","radiology")]
FILES += ["evaluation/short_v2/design.json","evaluation/primary_v1/audit.json",
          "evaluation/primary_v1/reader.md","evaluation/primary_v1/coordinator.md",
          "docs/ichi_primary.md","research/reader.html"]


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
    report=read(PUBLIC/"audit.json")
    if json.loads(json.dumps(info))!={k:report[k] for k in info}:
        raise ValueError("Audit mismatch")
    verify(ROOT)
    return dict(status="NOT FROZEN",unique_states=len(states),clusters=len(info["components"]),
                human_authorization="requires documented MTSU decision",
                pending=["faculty and investigator signoff","provenance attestation",
                         "independent source adjudication","provider, controller and budget lock"],
                candidates=locked_inputs())


if __name__=="__main__":
    print(json.dumps(status(),indent=2))
