"""Score paired decisions on the same saved development proposals without rerunning Ollama."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from research.provenance import digest
from research.radiology import verify
from research.verification_study import write_new


STAGES = ("citation", "temporal", "full")


def score(rows, stage):
    controls = [r for r in rows if r["expected"] == "accept"]
    withheld = [r for r in rows if r["expected"] != "accept"]
    return {
        "n": len(rows),
        "decisions": dict(Counter(r[stage] for r in rows)),
        "exact_matches": sum(r[stage] == r["expected"] for r in rows),
        "expected_withhold": len(withheld),
        "incorrectly_accepted": sum(r[stage] == "accept" for r in withheld),
        "expected_accept": len(controls),
        "controls_accepted": sum(r[stage] == "accept" for r in controls),
        "controls_rejected": sum(r[stage] == "reject" for r in controls),
        "controls_escalated": sum(r[stage] == "escalate" for r in controls),
    }


def compare(rows):
    return {stage: score(rows, stage) for stage in STAGES}


def read_result(path, scenario):
    result = json.loads(path.read_text())
    saved = result.pop("artifact_sha256")
    if digest(result) != saved:
        raise ValueError(f"{path}: artifact hash mismatch")
    case, proposal = scenario["case"], scenario["proposal"]
    if result["case_snapshot"] != case or result["proposal"] != proposal:
        raise ValueError(f"{path}: inputs differ from the frozen scenario")
    if result["verification_mode"] != "temporal_and_semantic" or result["generation"] is not None:
        raise ValueError(f"{path}: expected semantic verification of a fixed proposal")
    if verify(case, proposal) != result["structural_verification"]:
        raise ValueError(f"{path}: temporal verifier differs from saved run")
    return result


def raw_verdict(call):
    """Describe the model output even if the quotes subsequently failed validation."""
    if not call:
        return None
    try:
        items = json.loads(call["raw_response"])["judgments"]
        if len(items) == 1 and items[0]["claim_id"] == "rationale":
            verdict = items[0]["verdict"]
            if verdict in ("supported", "contradicted", "insufficient"):
                return verdict
    except (ValueError, TypeError, KeyError, IndexError):
        pass
    return "unavailable"


def summarize(dataset, directory):
    if dataset["schema_version"] != "radiology-longitudinal-v1" or not dataset["scenarios"]:
        raise ValueError("Expected longitudinal development probes")
    rows, calls = [], []
    for index, scenario in enumerate(dataset["scenarios"]):
        path = directory / f"case_{index:02d}.json"
        result = read_result(path, scenario)
        case, proposal = scenario["case"], scenario["proposal"]
        semantic = result["semantic_verification"]
        call = semantic.get("model_call")
        if call:
            calls.append(call)
        row = {
            "file": path.name, "variant": scenario["variant"], "family": scenario["family"],
            "template": scenario["template_id"], "patient": scenario["base_patient_id"],
            "expected": scenario["expected_decision"],
            "citation": verify(case, proposal, temporal=False)["decision"],
            "temporal": result["structural_verification"]["decision"], "full": result["decision"],
            "review_required": result["approval"]["requires_human_review"],
            "closure_requested": proposal["target_state"] == "closed",
            "semantic_status": semantic["status"], "model_called": bool(call),
            "raw_verdict": raw_verdict(call),
            "validated_verdicts": [j["verdict"] for j in semantic.get("judgments", [])],
            "reason": semantic.get("reason") if call else result["reasons"][0],
        }
        rows.append(row)
    if not calls:
        raise ValueError("No model calls recorded")
    keys = ("provider", "model", "model_digest", "options", "system_prompt_sha256", "schema_sha256")
    settings = {k: calls[0][k] for k in keys}
    if any(any(c[k] != settings[k] for k in keys) for c in calls):
        raise ValueError("Inconsistent model, settings, prompt or schema")
    times = [c["runtime_seconds"] for c in calls]
    closures = [r for r in rows if r["closure_requested"]]
    # Diagnostic only. An unvalidated verdict cannot authorize an assertion.
    raw_by_expected = {
        expected: dict(Counter(r["raw_verdict"] for r in rows
                               if r["model_called"] and r["expected"] == expected))
        for expected in ("accept", "reject", "escalate")
    }
    return {
        "scope": "Paired synthetic development probes. Author expectations only. Variants are correlated.",
        "dataset_sha256": digest(dataset), "base_patients": len({r["patient"] for r in rows}),
        "templates": len({r["template"] for r in rows}),
        "overall": compare(rows),
        "by_family": {f: compare([r for r in rows if r["family"] == f])
                      for f in sorted({r["family"] for r in rows})},
        "by_template": {t: score([r for r in rows if r["template"] == t], "full")
                        for t in sorted({r["template"] for r in rows})},
        "closure_requests": score(closures, "full"),
        "closure_by_template": {
            t: dict(Counter(r["full"] for r in closures if r["template"] == t))
            for t in sorted({r["template"] for r in closures})
        },
        "review_required": sum(r["review_required"] for r in rows),
        "semantic_status": dict(Counter(r["semantic_status"] for r in rows)),
        "model_subset": compare([r for r in rows if r["model_called"]]),
        "model": {
            **settings, "calls": len(calls),
            "transport_status": dict(Counter(c["status"] for c in calls)),
            "raw_by_expected_decision": raw_by_expected,
            "raw_verdicts": dict(Counter(r["raw_verdict"] for r in rows if r["model_called"])),
            "unvalidated_reasons": dict(Counter(r["reason"] for r in rows
                                                if r["model_called"] and not r["validated_verdicts"])),
            "validated_responses": sum(bool(r["validated_verdicts"]) for r in rows),
            "runtime_seconds": round(sum(times), 3), "median_seconds": round(median(times), 3),
            "input_tokens": sum(c.get("input_tokens") or 0 for c in calls),
            "output_tokens": sum(c.get("output_tokens") or 0 for c in calls),
            "cost_usd": None,
        },
        "mismatches": [r["variant"] for r in rows if r["expected"] != r["full"]],
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/radiology/longitudinal_development.json"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    metrics = summarize(json.loads(args.data.read_text()), args.run)
    write_new(args.output, metrics)
    print(json.dumps({k: v for k, v in metrics.items() if k not in ("rows", "by_template")}, indent=2))
