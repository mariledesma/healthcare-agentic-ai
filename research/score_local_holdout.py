"""Offline scoring and paired bootstrap for the locked local radiology checkpoint."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import quantiles

from research.local_holdout import LOCK, digest, preflight, read
from research.score_longitudinal import summarize
from research.verification_study import write_new


def paired_intervals(rows, repetitions=10_000):
    """One supported and one withhold proposal per resampled patient, always together."""
    histories = defaultdict(list)
    for row in rows:
        histories[row["patient"]].append(row)
    pairs = []
    for group in histories.values():
        if len(group) != 2 or sum(r["expected"] == "accept" for r in group) != 1:
            raise ValueError("Expected one supported and one withheld proposal per history")
        # First coordinate is the control, second the withholding challenge.
        pairs.append(tuple(int(r["full"] == "accept") - int(r["temporal"] == "accept")
                           for r in sorted(group, key=lambda r: r["expected"] != "accept")))
    if not pairs:
        raise ValueError("No paired outcomes")
    random = Random(42)
    samples = [[], []]
    n = len(pairs)
    for _ in range(repetitions):
        draw = random.choices(pairs, k=n)
        for i in (0, 1):
            samples[i].append(100 * sum(pair[i] for pair in draw) / n)
    result = {"histories": n, "resamples": repetitions, "seed": 42,
              "contrast": "full minus temporal, percentage points"}
    for i, name in enumerate(("control_retention", "incorrect_acceptance")):
        limits = quantiles(samples[i], n=40, method="inclusive")
        result[name] = {"change": 100 * sum(pair[i] for pair in pairs) / n,
                        "percentile_95": [round(limits[0], 3), round(limits[-1], 3)]}
    return result


def evaluate(directory):
    freeze, data = preflight()
    start, end = read(directory / "start.json"), read(directory / "complete.json")
    if start["freeze"] != freeze or start["lock"] != read(LOCK) or start["dataset_sha256"] != digest(data):
        raise ValueError("Run does not match the locked holdout")
    if end != {"dataset_sha256": digest(data), "proposals": len(data["scenarios"])}:
        raise ValueError("Missing or inconsistent completion record")
    report = summarize(data, directory)
    report["scope"] = ("Local synthetic holdout A. Fixed proposals with provisional author labels. "
                       "Paired variants share a history. No independent or clinical validation.")
    report["verifier_commit"] = freeze["commit"]
    report["run_commit"] = start["run_commit"]
    for key in ("model", "model_digest", "options"):
        if report["model"][key] != freeze[key]:
            raise ValueError("Inference settings do not match freeze")
    if report["model"]["system_prompt_sha256"] != digest(Path("prompts/semantic_catalog.txt").read_text()):
        raise ValueError("Semantic prompt changed")
    rows = report["rows"]
    for row in rows:
        record = read(directory / row["file"])
        if record["execution_performed"] or record["approval"]["message_sent"]:
            raise ValueError("Unexpected side effect")
    report["paired_intervals"] = {
        "overall": paired_intervals(rows),
        "text": paired_intervals([r for r in rows if r["family"] == "text"]),
    }
    report["review_flags_by_family"] = dict(Counter(r["family"] for r in rows if r["review_required"]))
    report["decision_matrix"] = {
        expected: dict(Counter(r["full"] for r in rows if r["expected"] == expected))
        for expected in ("accept", "reject", "escalate")
    }
    report["both_proposals_correct"] = sum(v["exact_matches"] == 2 for v in report["by_template"].values())
    report["paired_acceptance_changes"] = {
        label: dict(Counter(f"{r['temporal']} to {r['full']}" for r in rows
                            if (r["expected"] == "accept") == positive))
        for label, positive in (("control", True), ("withhold", False))
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    metrics = evaluate(args.run)
    write_new(args.output, metrics)
    print(metrics["overall"], metrics["paired_intervals"], metrics["mismatches"])
