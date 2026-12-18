"""Pilot D. Shared inputs, independent labels, offline validation and local collection."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from research.pilot import generation_inputs
from research.pilot_d_cases import pairs
from research.pilot_design import CONFIG, FIELDS, read, validate_output
from research.provenance import digest
from research.run_pilot_c import local_client
from research.temporal_study import ROSTER
from research.verification_study import write_new
from llm.llm_client import ModelError

DATA = Path("data/radiology/pilot_d.json")
ROOT = Path("results/radiology/pilot_d")
PROTOCOL = Path("evaluation/pilot_d/protocol.json")
PROMPT = Path("prompts/pilot_d.txt")


def obj(fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def tasks(rows):
    for row in rows:
        case = row["case"]
        _, indexed = generation_inputs(case)
        data = dict(indexed, candidate=row["proposal"], claims=row["claims"], roster=ROSTER)
        fields = dict(FIELDS)
        if row["claims"]:
            atom = obj(dict(evidence=fields.pop("evidence"), citations=FIELDS["citations"]))
            fields.update(first=atom, second=atom)
        yield case["case_id"], (PROMPT.read_text(), data, "paired_decision", obj(fields))


def protocol(rows):
    previous = read(Path("evaluation/pilot_c/partitions.json"))
    prior = read(Path("data/radiology/phase4_development.json"))["scenarios"]
    previous["phase4"] = dict(patients=[r["case"]["patient_id"] for r in prior],
                              templates=[r["template"] for r in prior])
    patients = Counter(r["case"]["patient_id"] for r in rows)
    templates = {r["template"] for r in rows}
    if len(patients) != 10 or set(patients.values()) != {2} or len(templates) != 10:
        raise ValueError("Expected ten pairs")
    for partition in previous.values():
        if patients.keys() & set(partition["patients"]) or templates.intersection(partition["templates"]):
            raise ValueError("Partition overlap")
    reserve = read(Path("evaluation/reserve_b_lock.json"))
    if sha256(Path(reserve["file"]).read_bytes()).hexdigest() != reserve["sha256"]:
        raise ValueError("Reserve changed")
    plan = read(CONFIG)
    plan.update(study="pilot-d-v1", attempts=1, max_usd=0.40, patients=sorted(patients),
                templates=sorted(templates), data=digest(rows),
                tasks={k: digest(args) for k, args in tasks(rows)})
    return plan


def preflight():
    rows = read(DATA)
    if rows != pairs() or protocol(rows) != read(PROTOCOL):
        raise ValueError("Pilot D input drift")
    return list(tasks(rows))


def collect_one(client, key, args, destination):
    path = destination / (key+".json")
    if path.exists():
        load_record(path, key, args)
        return
    output = None
    try:
        answer = client.generate_json(*args)
        validate_output(answer, args[-1])
        status, output = "valid", answer
    except (ModelError, ValueError) as error:
        status = type(error).__name__
    call = client.last_call
    if call["provider"] == "ollama" and call.get("model_digest") != read(PROTOCOL)["providers"]["local"]["digest"]:
        status, output = "model_mismatch", None
    record = dict(key=key, task=digest(args), status=status, output=output, call=call)
    write_new(path, dict(record, checksum=digest(record)))
    print(key, status, flush=True)
    if status == "model_mismatch":
        raise ValueError("Stop on identity mismatch")


def load_record(path, key, args):
    record = read(path)
    if record.pop("checksum") != digest(record) or record["key"] != key or record["task"] != digest(args):
        raise ValueError("Cache drift")
    return record


if __name__ == "__main__":
    locked = preflight()
    client = local_client(read(PROTOCOL))
    for key, args in locked:
        collect_one(client, key, args, ROOT/"local")
