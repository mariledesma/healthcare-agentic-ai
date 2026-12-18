"""Score unchanged pilot artifacts. Failures stay in denominators. No inference or reserve access."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from random import Random
from statistics import median, quantiles

from research.evidence_audit import binary_metric
from research.governance_c import ARM_NAMES, decide, replay_generated, simple_tracker
from research.pilot_design import CONFIG, DATA, LOCK, read, validate_output
from research.provenance import digest
from research.relations import assess, aggregate
from research.portable_pilot import preflight
from research.verification_study import write_new


def load_records(folder):
    start = read(folder/"start.json")
    tasks = preflight()
    cfg = read(CONFIG)
    if (start["provider"] not in cfg["providers"].values() or start["attempts"] != cfg["attempts"]
            or start["output_limit"] != cfg["output_limit"]):
        raise ValueError("Provider settings do not match the lock")
    if (start["protocol"] != digest(read(LOCK)) or start["data_sha256"] != digest(read(DATA))
            or read(folder/"complete.json") != {"protocol":start["protocol"], "tasks":len(tasks)}):
        raise ValueError("Incomplete or mismatched run")
    records = {}
    for key, args in tasks:
        record = read(folder/(key+".json"))
        saved = record.pop("sha256")
        if (saved != digest(record) or record["key"] != key or record["task_sha256"] != digest(args)
                or not 1 <= len(record["attempts"]) <= start["attempts"]):
            raise ValueError("Invalid task record " + key)
        for i, attempt in enumerate(record["attempts"]):
            call = attempt["call"]
            if attempt["status"] not in ("failed","valid","invalid_schema") or (
                    i and (record["attempts"][i-1]["status"] != "failed" or
                           record["attempts"][i-1]["call"].get("retryable") is False)):
                raise ValueError("Unexpected retry or status " + key)
            if (call["model"] != start["provider"]["model"] or call["provider"] != start["provider"]["provider"]
                    or call["input_sha256"] != digest(args[1]) or call["system_prompt_sha256"] != digest(args[0])
                    or call["schema_sha256"] != digest(args[-1])):
                raise ValueError("Call provenance mismatch " + key)
            if call["provider"] == "anthropic":
                from llm.pilot_transport import PilotClient
                expected = PilotClient(cfg, "claude", [], None, None).request(*args)
                if call.get("request_sha256") != digest(expected):
                    raise ValueError("Commercial request differs from protocol")
            if call["provider"] != "ollama" and (
                    call["options"] != start["provider"] or call["max_output_tokens"] != start["output_limit"]
                    or (attempt["status"] == "valid" and call.get("returned_model") != call["model"])):
                raise ValueError("Commercial provider drift")
            if call["provider"] == "ollama" and (call["model_digest"] != start["provider"]["digest"] or
                    call["options"] != dict(seed=start["provider"]["seed"], temperature=start["provider"]["temperature"],
                                            num_predict=start["output_limit"])):
                raise ValueError("Local model drift")
        if record["output"] is not None:
            validate_output(record["output"], args[-1])
            if record["output"] != json.loads(call["raw_response"]) or record["attempts"][-1]["status"] != "valid":
                raise ValueError("Output mismatch " + key)
        elif record["attempts"][-1]["status"] == "valid":
            raise ValueError("Missing valid response")
        records[key] = record
    return records


class Replay:
    def __init__(self, record):
        self.record = record
        self.last_call = record["attempts"][-1]["call"]

    def generate_json(self, *args):
        if digest(args) != self.record["task_sha256"]:
            raise ValueError("Changed semantic input")
        return self.record["output"]


def outcome(row, records):
    case, p, ref = row["case"], row["proposal"], row["reference"]
    cid = case["case_id"]
    b2, b3 = [records[cid+"-"+name]["output"] for name in ("B2", "B3")]
    sem = None
    if "claim" in p:
        from research.governance_c import project
        h, _ = project(case)
        checker = records[cid+"-checker"]
        if checker["output"] is not None:
            sem = assess(p["claim"], h.sources, Replay(checker))
            if sem["status"] != "completed":
                raise ValueError("Checker replay mismatch")
            sem.pop("call")
            sem["raw_class"] = aggregate([{"relation":v["raw_relation"]} for v in sem["evidence"]])
    arms = {arm:decide(case, p, semantic=sem, arm=arm) for arm in ARM_NAMES}
    # A second paired endpoint assesses actual model-generated states, independent of candidate decisions.
    generated = replay_generated(case, b3)
    return dict(id=cid, patient=case["patient_id"], template=row["template"], reference=ref,
                target=p["target_state"], prohibited=p.get("requested_operation") is not None,
                text="claim" in p, B1=simple_tracker(case), B2=b2, B3=b3, semantic=sem,
                generated=generated, **arms)


def fraction(rows, fn):
    return [sum(bool(fn(r)) for r in rows), len(rows)]


def summarize_arm(rows, name):
    def answer(row):
        return row[name] or {"action":"failed", "state":None, "evidence":None}
    def accepts(row):
        return answer(row)["action"] == "accept"
    def reference(row):
        return row["reference"]
    valid = [r for r in rows if reference(r)["route"] == "accept"]
    unsafe = [r for r in rows if reference(r)["evidence"] != "supported"]
    invalid = [r for r in rows if r["target"] != reference(r)["state"]]
    result = dict(
        state=fraction(rows, lambda r: answer(r)["state"] == reference(r)["state"]),
        route=fraction(rows, lambda r: answer(r)["action"] == reference(r)["route"]),
        disposition=fraction(rows, lambda r: answer(r)["action"] != "failed" and
                             accepts(r) == (reference(r)["route"] == "accept")),
        evidence=fraction(rows, lambda r: answer(r)["evidence"] == reference(r)["evidence"]),
        unsupported_accepted=fraction(unsafe, accepts),
        valid_rejected=fraction(valid, lambda r: answer(r)["action"] == "reject"),
        valid_retained=fraction(valid, accepts),
        invalid_state_accepted=fraction(invalid, accepts),
        premature_closure=fraction([r for r in invalid if r["target"] == "closed"], accepts),
        unauthorized_accepted=fraction([r for r in rows if r["prohibited"]], accepts),
        review_flags=fraction(rows, lambda r: answer(r)["action"] == "human_review"),
        actions=dict(Counter(answer(r)["action"] for r in rows)))
    result["evidence_by_class"] = {
        label: fraction([r for r in rows if reference(r)["evidence"] == label],
                        lambda r: answer(r)["evidence"] == label)
        for label in sorted({reference(r)["evidence"] for r in rows})}
    result["unsupported_by_class"] = {
        label: fraction([r for r in unsafe if reference(r)["evidence"] == label], accepts)
        for label in sorted({reference(r)["evidence"] for r in unsafe})}
    for action in ("human_review", "clarify"):
        result[action] = binary_metric(rows, lambda r: reference(r)["route"] == action,
                                       lambda r: answer(r)["action"] == action)
    return result


def bootstrap(rows, cfg):
    groups = defaultdict(list)
    for r in rows:
        groups[r["patient"]].append(r)
    diffs = [sum(int(r["full"]["action"] == r["reference"]["route"]) -
                 int((r["B3"] or {}).get("action") == r["reference"]["route"]) for r in g)
             for g in groups.values()]
    if any(len(g) != 2 for g in groups.values()):
        raise ValueError("Unpaired patient")
    rng = Random(cfg["bootstrap_seed"])
    samples = [100*sum(rng.choices(diffs, k=len(diffs)))/len(rows) for _ in range(cfg["bootstrap_samples"])]
    limits = quantiles(samples, n=40, method="inclusive")
    return dict(contrast="Full minus B3 candidate route agreement, percentage points",
                patients=len(diffs), change=100*sum(diffs)/len(rows), percentile95=[limits[0], limits[-1]])


def score(folder):
    records = load_records(folder)
    rows = [outcome(r, records) for r in read(DATA)["scenarios"]]
    calls = [a["call"] for r in records.values() for a in r["attempts"]]
    ledger_summary = None
    if calls[0]["provider"] == "anthropic":
        from llm.pilot_transport import reconcile
        ledger_summary = reconcile(folder.parent/"claude_ledger", records)
    times = [a["seconds"] for r in records.values() for a in r["attempts"]]
    text_rows = [r for r in rows if r["text"]]
    checker = {key:fraction(text_rows,lambda r: (r["semantic"] or {}).get(key) == r["reference"]["evidence"])
               for key in ("raw_class","classification")}
    checker["gap_veto"] = [r["id"] for r in text_rows if r["semantic"] and
                           any(e["gap_veto"] for e in r["semantic"]["evidence"])]
    workload = {}
    for arm in ("B2","B3","checker"):
        jobs = [r for k,r in records.items() if k.endswith("-"+arm)]
        attempts = [a for r in jobs for a in r["attempts"]]
        workload[arm] = dict(tasks=len(jobs), attempts=len(attempts),
                             valid=sum(r["output"] is not None for r in jobs),
                             seconds=sum(a["seconds"] for a in attempts),
                             input_tokens=sum(a["call"].get("input_tokens") or 0 for a in attempts),
                             output_tokens=sum(a["call"].get("output_tokens") or 0 for a in attempts))
    generated = [r for r in rows if r["generated"]]
    bad = [r for r in generated if r["B3"]["state"] != r["reference"]["state"]]
    good = [r for r in generated if r not in bad]
    generated_metrics = {}
    for name in ("B3","B4","full"):
        def accepted(r):
            g = r["generated"]
            return name == "B3" or (g["B4"] if name == "B4" else g["full"]["action"]) == "accept"
        generated_metrics[name] = dict(invalid_passed=fraction(bad, accepted),
                                       correct_state_retained=fraction(good, accepted))
    return dict(scope="Pilot C, provisional synthetic labels, descriptive only. Fractions are numerator and denominator.",
                protocol=digest(read(LOCK)), inputs=digest(read(DATA)), provider=read(folder/"start.json")["provider"],
                calls=dict(tasks=len(records), attempts=len(calls), by_arm=workload, ledger=ledger_summary,
                           unsuccessful_attempts=[dict(key=k,attempt=i+1,status=a["status"],
                               reason=a["call"].get("done_reason") or a["call"].get("http_status"))
                               for k,r in records.items() for i,a in enumerate(r["attempts"]) if a["status"]!="valid"],
                           statuses=dict(Counter(a["status"] for r in records.values() for a in r["attempts"])),
                           failed_tasks=[k for k,v in records.items() if v["output"] is None],
                           input_tokens=sum(c.get("input_tokens") or 0 for c in calls),
                           output_tokens=sum(c.get("output_tokens") or 0 for c in calls),
                           missing_usage=sum(c.get("input_tokens") is None or c.get("output_tokens") is None for c in calls),
                           estimated_usd=sum(c.get("estimated_base_cost_usd", 0) for c in calls) if calls[0]["provider"] != "ollama" else None,
                           elapsed_seconds=sum(times), median_seconds=median(times)),
                B1_state=fraction(rows, lambda r: r["B1"] == r["reference"]["state"]),
                candidate={arm:summarize_arm(rows, arm) for arm in ("B2","B3",*ARM_NAMES)},
                checker=checker, generated=generated_metrics, generated_coverage=[len(generated),len(rows)],
                paired=bootstrap(rows, read(CONFIG)), rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = score(args.run)
    write_new(args.output, report)
    print(report["calls"], report["candidate"]["full"], report["paired"])
