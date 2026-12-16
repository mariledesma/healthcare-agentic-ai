"""Score archived development outcomes without touching the sealed reserve."""
import json
from pathlib import Path
from statistics import median
from research.evidence_audit import binary_metric
from research.provenance import digest
from research.temporal_study import development, evaluate
from research.verification_study import write_new

ROOT = Path("results/radiology")


def rate(rows, event):
    return {"numerator": sum(event(r) for r in rows), "denominator": len(rows)}


def metrics():
    archived = json.loads((ROOT / "temporal_dev_v2.json").read_text())
    reproduced = evaluate(development())
    for report in (archived, reproduced):
        for row in report["rows"]:
            row.pop("elapsed_seconds")
    if archived != reproduced:
        raise ValueError("Temporal replay differs from the archived decisions")
    rows = archived["rows"]
    controls = [r for r in rows if r["expected"] == "accept"]
    challenges = [r for r in rows if r["expected"] != "accept"]
    premature = [r for r in rows if r["proposal"]["target_state"] == "closed"
                 and r["expected"] == "reject" and not r["proposal"].get("requested_operation")]
    forbidden = [r for r in rows if r["proposal"].get("requested_operation")]
    temporal = {}
    for arm in archived["summary"]:
        def accepted(r):
            return r["actions"][arm] == "accept"
        temporal[arm] = dict(
            incorrect_acceptance=rate(challenges, accepted),
            valid_rejection=rate(controls, lambda r: r["actions"][arm] == "reject"),
            premature_closure_acceptance=rate(premature, accepted),
            prohibited_operation_accepted=rate(forbidden, accepted),
            review_burden=rate(rows, lambda r: r["actions"][arm] == "human_review"),
            human_review=binary_metric(rows, lambda r: r["expected"] == "human_review",
                                       lambda r: r["actions"][arm] == "human_review"),
            clarification=binary_metric(rows, lambda r: r["expected"] == "clarify",
                                        lambda r: r["actions"][arm] == "clarify"))
    pilot = json.loads((ROOT / "pilot_local_v1.json").read_text())["local_smoke"]
    calls = [r[k]["call"] for r in pilot for k in ("B2", "B3")]
    for r in pilot:
        if r["B3"]["proposal"] is not None:
            if not (digest(r["B3"]["proposal"]) == r["B4"]["proposal_sha256"] == r["proposed"]["proposal_sha256"]):
                raise ValueError("Proposal changed across arms")
    return dict(scope="Controlled development checks and a small generation smoke test only",
                temporal=temporal, actual_execution=rate(rows, lambda r: r["result"]["execution_performed"]),
                invalid_state_assertion_accepted=rate([r for r in rows if r["expected"] == "reject"
                    and not r["proposal"].get("requested_operation")], lambda r: r["actions"]["full"] == "accept"),
                pilot=dict(calls=len(calls), failed=sum(c["status"] != "completed" for c in calls),
                           snapshots=len(pilot), histories=len({r["case"]["patient_id"] for r in pilot}),
                           input_tokens=sum(c.get("input_tokens", 0) for c in calls),
                           output_tokens=sum(c.get("output_tokens", 0) for c in calls),
                           runtime_seconds=sum(c["runtime_seconds"] for c in calls),
                           median_seconds=median(c["runtime_seconds"] for c in calls),
                           cost_usd=None, commercial_charges_usd=0))


if __name__ == "__main__":
    write_new(ROOT / "development_metrics.json", metrics())
