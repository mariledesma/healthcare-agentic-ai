"""Offline-only pre-resume audit of the first locked Claude generation."""
import json
from pathlib import Path

from llm.pilot_transport import PilotClient, preview, reconcile
from research.pilot_design import CONFIG, DATA, LOCK, read, validate_output
from research.pilot_integrity import verify_analysis
from research.portable_pilot import OUTPUT, preflight
from research.provenance import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(folder=OUTPUT / "claude"):
    verify_analysis()
    cfg, tasks = read(CONFIG), preflight()
    key, args = tasks[0]
    provider = cfg["providers"]["claude"]
    require({p.name for p in folder.iterdir()} == {"start.json", key + ".json"},
            "Expected only one saved task and the run header")
    header = read(folder / "start.json")
    require(header["provider"] == provider and header["protocol"] == digest(read(LOCK))
            and header["data_sha256"] == digest(read(DATA))
            and header["attempts"] == cfg["attempts"] and header["output_limit"] == cfg["output_limit"],
            "Unexpected run settings")
    record = read(folder / (key + ".json"))
    checksum = record.pop("sha256")
    require(checksum == digest(record) and record["key"] == key and record["task_sha256"] == digest(args),
            "Task provenance mismatch")
    require(len(record["attempts"]) == 1, "Review any retries before resuming")
    attempt = record["attempts"][0]
    call = attempt["call"]
    request = PilotClient(cfg, "claude", [], None, None).request(*args)
    expected = dict(provider="anthropic", model=provider["model"], returned_model=provider["model"],
                    options=provider, max_output_tokens=cfg["output_limit"], status="completed",
                    request_sha256=digest(request), input_sha256=digest(args[1]),
                    schema_name=args[2], schema_sha256=digest(args[3]), system_prompt_sha256=digest(args[0]))
    require(all(call.get(k) == v for k,v in expected.items()) and attempt["status"] == "valid",
            "Unexpected model, parameters, request or completion status")
    validate_output(record["output"], args[-1])
    require(json.loads(call["raw_response"]) == record["output"], "Inconsistent raw response")
    counts = (call["counted_input_tokens"], call["input_tokens"], call["output_tokens"])
    limits = (cfg["input_reserve"] - 1000, cfg["input_reserve"], cfg["output_limit"])
    require(all(type(n) is int and 0 < n <= cap for n,cap in zip(counts,limits)), "Invalid usage")
    ledger = reconcile(folder.parent / "claude_ledger", {key:record})
    require(not ledger["requires_reconciliation"] and ledger["reserved"] == 1, "Review usage ledger")
    cost = (counts[1]*provider["input_per_million"] + counts[2]*provider["output_per_million"])/1e6
    reserve = preview(cfg,"claude",tasks)
    require(call["estimated_base_cost_usd"] == cost and cost <= reserve["per_attempt_usd"]
            and reserve["retry_inclusive_reserve_usd"] <= min(5,cfg["max_usd"]), "Unexpected cost")
    return dict(task=key, model=provider["model"], estimated_input=counts[0], input_tokens=counts[1],
                output_tokens=counts[2], estimated_usd=cost, seconds=attempt["seconds"],
                ledger=ledger, remaining_tasks=len(tasks)-1, status="technical checks passed")


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
