"""Score paired decisions on the same saved development proposals without rerunning Ollama."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from research.provenance import digest
from research.radiology import verify
from research.semantic import (catalog_schema, claim_items, current_evidence,
                               group_identical_claims, quote_catalog, resolve_quotes, validate_judgments)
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


def audit_catalog(case, proposal, semantic, path):
    """Rebuild the exact inference catalog, then replay validated quote selections."""
    call = semantic["model_call"]
    events = current_evidence(case)
    catalog = quote_catalog(events)
    groups = group_identical_claims(claim_items(proposal))
    unique = [item for item, _ in groups]
    schema = catalog_schema(unique, catalog)
    if semantic["quote_catalog"] != catalog or call["schema_sha256"] != digest(schema):
        raise ValueError(f"{path}: catalog or response schema mismatch")
    payload = {"as_of": case["as_of"], "finding_id": case["finding_id"],
               "claims": unique, "events": events, "quote_catalog": catalog}
    if call.get("provider") == "ollama" and call["input_sha256"] != digest(payload):
        raise ValueError(f"{path}: inference payload mismatch")
    if not semantic["judgments"]:
        return
    output = resolve_quotes(json.loads(call["raw_response"]), catalog)
    validated = validate_judgments(output, unique, {e["event_id"]: e for e in events})
    aliases = {item["claim_id"]: ids for item, ids in groups}
    expanded = [{**row, "claim_id": cid} for row in validated for cid in aliases[row["claim_id"]]]
    if expanded != semantic["judgments"]:
        raise ValueError(f"{path}: judgments differ from the raw model selections")


def summarize(dataset, directory):
    if dataset["schema_version"] != "radiology-longitudinal-v1" or not dataset["scenarios"]:
        raise ValueError("Expected longitudinal development probes")
    rows, calls = [], []
    schema_versions = set()
    for index, scenario in enumerate(dataset["scenarios"]):
        path = directory / f"case_{index:02d}.json"
        result = read_result(path, scenario)
        case, proposal = scenario["case"], scenario["proposal"]
        semantic = result["semantic_verification"]
        call = semantic.get("model_call")
        if call:
            calls.append(call)
            version = semantic.get("schema_version", "static")
            schema_versions.add(version)
            if version == "quote-catalog-v1":
                audit_catalog(case, proposal, semantic, path)
            elif version != "static":
                raise ValueError("Unknown schema version")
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
            "model_error": semantic.get("model_error"),
            "guard_reasons": [f["reason"] for f in semantic.get("contradiction_checks", [])],
        }
        rows.append(row)
    if not calls:
        raise ValueError("No model calls recorded")
    if len(schema_versions) != 1:
        raise ValueError("Mixed response schema versions")
    keys = ("provider", "model", "model_digest", "options", "system_prompt_sha256")
    if schema_versions == {"static"}:
        keys += ("schema_sha256",)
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
        "guarded_proposals": sum(bool(r["guard_reasons"]) for r in rows),
        "guarded_raw_support": sum(bool(r["guard_reasons"]) and r["raw_verdict"] == "supported"
                                   for r in rows),
        "guard_reason_counts": dict(Counter(reason for r in rows for reason in set(r["guard_reasons"]))),
        "model_subset": compare([r for r in rows if r["model_called"]]),
        "model": {
            **settings, "calls": len(calls),
            "schema_version": next(iter(schema_versions)),
            "distinct_schema_hashes": len({c["schema_sha256"] for c in calls}),
            "transport_status": dict(Counter(c["status"] for c in calls)),
            "raw_by_expected_decision": raw_by_expected,
            "raw_verdicts": dict(Counter(r["raw_verdict"] for r in rows if r["model_called"])),
            "unvalidated_reasons": dict(Counter(r["model_error"] or r["reason"] for r in rows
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
