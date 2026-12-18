"""Single-pass loopback MedGemma collection with precommitted inputs and no retries."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from research.phase4d_cases import examples
from research.phase4c_local import request
from research.pilot_d import PROTOCOL, collect_one, load_record, local_client, read, write_new
from research.pilot_design import CLASSES, ROUTES
from research.provenance import digest
from research.radiology import timestamp

BASE = Path("evaluation/phase4d")
FREEZE = BASE/"freeze.json"
FREEZE_HASH = "8f1483122a2cb274fa377d723f4fad26a7dac2878bcee3648e2d0b9fd4745001"
ROOT = Path("results/radiology/phase4d")
DATA = Path("data/radiology/phase4d_generalization.json")
LOCK = BASE/"inputs.json"


def checksum(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def verify_freeze():
    if checksum(FREEZE) != FREEZE_HASH:
        raise ValueError("Unknown freeze")
    for path, value in read(FREEZE)["files"].items():
        if checksum(path) != value:
            raise ValueError(f"Frozen dependency changed: {path}")
    reserve = read(Path("evaluation/reserve_b_lock.json"))
    if checksum(reserve["file"]) != reserve["sha256"]:
        raise ValueError("Reserve integrity failure")


def normalized(text):
    return " ".join(re.findall(r"\w+",text.casefold()))


def objects(value):
    if isinstance(value,dict):
        yield value
        for child in value.values():
            yield from objects(child)
    elif isinstance(value,list):
        for child in value:
            yield from objects(child)


def check_split(rows):
    patients, templates, texts, ids = set(), set(), set(), set()
    for group in read(Path("evaluation/pilot_c/partitions.json")).values():
        patients.update(group["patients"])
        templates.update(group["templates"])
    for path in DATA.parent.glob("*.json"):
        if path.name in {DATA.name,"reserve_b.json"}:
            continue
        for item in objects(read(path)):
            patients.add(item.get("patient_id"))
            templates.add(item.get("template"))
            ids.add(item.get("case_id"))
            if item.get("kind")=="report" and item.get("text"):
                texts.add(normalized(item["text"]))
    unique = set()
    if len(rows)!=24:
        raise ValueError("Expected 24 planned observations")
    for left,right in zip(rows[::2],rows[1::2],strict=True):
        person = left["case"]["patient_id"]
        template = left["template"]
        if person in patients or template in templates:
            raise ValueError("Patient or template reused")
        patients.add(person)
        templates.add(template)
        reports=set()
        for row in [left,right]:
            case = row["case"]
            if (case["patient_id"]!=person or row["template"]!=template or case["case_id"] in ids
                    or case["data_origin"]!="independent_synthetic" or row["split"]!="phase4d_generalization"):
                raise ValueError("Invalid pair or origin")
            ids.add(case["case_id"])
            reports.update(normalized(e["text"]) for e in case["events"] if e["kind"]=="report")
            ref = row["reference"]
            if (ref["action"] not in ROUTES or not ref["rationale"] or set(ref["classes"])-set(CLASSES)
                    or len(ref["classes"]) != (len(row["claims"]) or 1)):
                raise ValueError("Reference contract")
            _, args = request(row)
            payload=args[1]
            if set(payload)!={"finding_id","as_of","events","report_index","exam_ids","candidate","claims","roster"}:
                raise ValueError("Invalid inference fields")
            for e in payload["events"]:
                if e["finding_id"]!=case["finding_id"] or max(timestamp(e[k]) for k in
                        ("occurred_at","recorded_at"))>timestamp(case["as_of"]):
                    raise ValueError("Evidence leakage")
            # Detect duplicated tasks independently of patient and case IDs.
            clean=dict(payload, events=[{k:v for k,v in e.items() if k!="patient_id"} for e in payload["events"]])
            unique.add(digest(clean))
        if reports & texts:
            raise ValueError("Report text reused")
        texts.update(reports)
    if len(unique)!=24 or Counter(len(r["claims"]) for r in rows)!={0:12,2:12}:
        raise ValueError("Task duplication or unexpected mix")


def inputs(rows):
    verify_freeze()
    check_split(rows)
    return dict(freeze=FREEZE_HASH, dataset=digest(rows), model=read(PROTOCOL)["providers"]["local"],
                output_limit=512, attempts=1, timeout_seconds=300,
                tasks={k:digest(args) for k,args in map(request,rows)},
                files={f:checksum(f) for f in ("research/phase4d_cases.py","research/phase4d_local.py")})


def preflight():
    rows=read(DATA)
    if rows!=examples() or inputs(rows)!=read(LOCK):
        raise ValueError("Scenario or protocol drift")
    return rows


def main():
    rows=preflight()
    folder=ROOT/"local"
    client=None
    for row in rows:
        key,args=request(row)
        path=folder/(key+".json")
        if path.exists():
            load_record(path,key,args)
            continue
        if client is None:
            client=local_client(read(PROTOCOL))
            client.timeout=read(LOCK)["timeout_seconds"]
        verify_freeze()
        # An interrupted attempt needs manual reconciliation, never a blind retry.
        write_new(ROOT/"attempts"/(key+".json"),dict(task=digest(args),key=key,attempt=1))
        collect_one(client,key,args,folder)


if __name__=="__main__":
    main()
