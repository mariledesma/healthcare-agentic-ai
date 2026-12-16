"""Locked local evaluation of fixed synthetic proposals. Run from the repository root."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

from llm.llm_client import LLMClient
from research.provenance import digest
from research.radiology import validate
from research.verification_study import write_new
from run_prototype import run_pipeline

FREEZE = Path("evaluation/local_freeze_v1.json")
DATA = Path("data/radiology/local_holdout_a.json")
LOCK = Path("evaluation/local_holdout_a_lock.json")
RUNNER = Path("research/local_holdout.py")
PREVIOUS = ("complete", "scheduled_not_closed", "semantic_development",
            "diagnostic_certainty", "longitudinal_development")


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze(freeze):
    for filename, expected in freeze["files"].items():
        if sha(Path(filename)) != expected:
            raise ValueError(f"Frozen file changed: {filename}")


def check_split(data):
    previous = []
    for name in PREVIOUS:
        old = read(DATA.with_name(name + ".json"))
        previous.extend(old.get("scenarios", [old]))
    patients = {s["case"]["patient_id"] for s in previous}
    cases = {s["case"]["case_id"] for s in previous}
    templates = {s.get("template_id") for s in previous}
    reports = {e["text"].casefold() for s in previous for e in s["case"]["events"] if e["kind"] == "report"}
    rationales = {s["proposal"].get("rationale", "").casefold() for s in previous}
    grouped = defaultdict(list)
    rows = data["scenarios"]
    for row in rows:
        case, proposal = row["case"], row["proposal"]
        validate(case)
        if row["split"] != "test" or case["patient_id"] != row["base_patient_id"]:
            raise ValueError("Invalid split or patient group")
        if case["patient_id"] in patients or case["case_id"] in cases or row["template_id"] in templates:
            raise ValueError("Development identifier overlap")
        if any(e["text"].casefold() in reports for e in case["events"] if e["kind"] == "report"):
            raise ValueError("Repeated development report")
        if "rationale" in proposal and proposal["rationale"].casefold() in rationales:
            raise ValueError("Repeated development rationale")
        if row["expected_decision"] not in ("accept", "escalate", "reject") or not row["explanation"]:
            raise ValueError("Missing expectation")
        grouped[row["template_id"]].append(row)
    if (len(grouped) != 20 or len({r["base_patient_id"] for r in rows}) != 20
            or len({r["case"]["case_id"] for r in rows}) != 20
            or len({r["variant"] for r in rows}) != 40
            or Counter(r["family"] for r in rows) != {"text": 20, "timeline": 20}):
        raise ValueError("Unexpected holdout composition")
    for pair in grouped.values():
        if (len(pair) != 2 or pair[0]["case"] != pair[1]["case"]
                or pair[0]["family"] != pair[1]["family"] or pair[0]["proposal"] == pair[1]["proposal"]
                or sum(r["expected_decision"] == "accept" for r in pair) != 1):
            raise ValueError("Unpaired template")


def preflight():
    lock, freeze, data = read(LOCK), read(FREEZE), read(DATA)
    for file, expected in lock["files"].items():
        if sha(Path(file)) != expected:
            raise ValueError(f"Locked input changed: {file}")
    check_freeze(freeze)
    check_split(data)
    return freeze, data


def run(output):
    freeze, data = preflight()
    client = LLMClient()
    ready = client.readiness()
    if (not ready["ready"] or ready["model_digest"] != freeze["model_digest"]
            or client.model != freeze["model"] or client.seed != freeze["options"]["seed"]
            or client.max_tokens != freeze["options"]["num_predict"] or client.timeout != freeze["timeout_seconds"]):
        raise ValueError("Frozen local model or inference settings unavailable")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    output.mkdir(parents=True, exist_ok=False)
    write_new(output / "start.json", dict(run_commit=commit, freeze=freeze, lock=read(LOCK),
                                         dataset_sha256=digest(data), model=ready))
    for i, row in enumerate(data["scenarios"]):
        result = run_pipeline(row["case"], row["proposal"], semantic=True, client=client)
        write_new(output / f"case_{i:02d}.json", result)
        call = result["semantic_verification"].get("model_call")
        if call and (call["options"] != freeze["options"] or call.get("model_digest") != freeze["model_digest"]):
            raise ValueError("Model changed during run")
        print(i + 1, row["variant"], call["status"] if call else "structural", flush=True)
    preflight()
    write_new(output / "complete.json", {"proposals": len(data["scenarios"]), "dataset_sha256": digest(data)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
