"""One local development pass. No frozen holdout proposals or labels enter inference."""
import argparse
from collections import Counter
import json
from pathlib import Path
from llm.llm_client import LLMClient
from research.provenance import digest
from research.relations import aggregate, assess
from research.verification_study import write_new


def run(output):
    data = json.loads(Path("data/radiology/relations_dev.json").read_text())
    client = LLMClient()
    ready = client.readiness()
    if not ready["ready"] or client.model != "medgemma1.5:4b":
        raise ValueError("Local MedGemma required")
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for patient, expected, claim, texts in data:
        sources = [dict(event_id=f"e{i}", text=t) for i, t in enumerate(texts)]
        result = assess(claim, sources, client)
        raw = aggregate([{"relation": r["raw_relation"]} for r in result["evidence"]])
        row = dict(patient=patient, expected=expected, claim=claim, sources=sources, result=result,
                   raw_class=raw if result["status"] == "completed" else None)
        row["sha256"] = digest(row)
        write_new(output / f"{patient}.json", row)
        rows.append(row)
        print(patient, result["status"], flush=True)
    completed = [r for r in rows if r["result"]["status"] == "completed"]
    calls = [r["result"]["call"] for r in rows]
    report = dict(scope="Synthetic development examples only", dataset_sha256=digest(data),
                  model=ready, n=len(rows), validated=len(completed), failed=len(rows)-len(completed),
                  correct=sum(r["result"]["classification"] == r["expected"] for r in completed),
                  raw_correct=sum(r["raw_class"] == r["expected"] for r in completed),
                  confusion={c:dict(Counter(r["result"]["classification"] for r in completed
                                            if r["expected"] == c)) for c in sorted({r["expected"] for r in rows})},
                  input_tokens=sum(c.get("input_tokens") or 0 for c in calls),
                  output_tokens=sum(c.get("output_tokens") or 0 for c in calls),
                  runtime_seconds=sum(c["runtime_seconds"] for c in calls), cost_usd=None)
    write_new(output / "summary.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
