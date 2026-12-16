"""Check that two completed runs used identical inputs and local inference settings."""
import argparse
from collections import Counter
import json
from pathlib import Path

from research.score_longitudinal import summarize
from research.verification_study import write_new


def compare_runs(before, after):
    if before["dataset_sha256"] != after["dataset_sha256"]:
        raise ValueError("Dataset changed")
    for key in ("provider", "model", "model_digest", "options"):
        if before["model"][key] != after["model"][key]:
            raise ValueError(f"Model setting changed: {key}")
    transitions = Counter()
    changes = []
    for first, second in zip(before["rows"], after["rows"], strict=True):
        for key in ("variant", "expected", "temporal", "citation", "model_called"):
            if first[key] != second[key]:
                raise ValueError(f"Unpaired {key} in {first['file']}")
        transitions[f"{first['full']} to {second['full']}"] += 1
        if first["full"] != second["full"]:
            changes.append({"variant": first["variant"], "expected": first["expected"],
                            "before": first["full"], "after": second["full"]})

    def summary(report):
        return {**report["overall"]["full"],
                "review_required": report["review_required"],
                "semantic_calls": report["model"]["calls"],
                "validated_responses": report["model"]["validated_responses"],
                "validation_failures": report["model"]["unvalidated_reasons"],
                "model_runtime_seconds": report["model"]["runtime_seconds"],
                "guarded_proposals": report["guarded_proposals"],
                "guarded_raw_support": report["guarded_raw_support"]}

    return {
        "dataset_sha256": before["dataset_sha256"],
        "model_digest": before["model"]["model_digest"],
        "options": before["model"]["options"],
        "before": summary(before), "after": summary(after),
        "transitions": dict(transitions), "changes": changes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/radiology/longitudinal_development.json"))
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.data.read_text())
    comparison = compare_runs(summarize(data, args.before), summarize(data, args.after))
    write_new(args.output, comparison)
    print(json.dumps(comparison, indent=2))
