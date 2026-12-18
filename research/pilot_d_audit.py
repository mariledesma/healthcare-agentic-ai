"""Offline supplemental analysis of the locked Pilot D recordings. No provider calls."""
import json
from collections import Counter, defaultdict
from random import Random
from llm.sonnet_budget import SCALE, RESERVE, load, totals
from research.compare_d import matched
from research.pilot_d import ROOT, read, load_record
from research.provenance import digest
from research.score_d import score, verify_lock
from research.sonnet_d import locked, reconcile, BOUND
from research.verification_study import write_new


def audit_spend():
    _, tasks = locked()
    n, spent = reconcile(ROOT, tasks)
    with (ROOT/"sonnet_spend.jsonl").open() as stream:
        ledger = load(stream)
    _, pending, _, attempts = totals(ledger)
    if n != len(tasks) or pending or len(ledger) != 2*n or set(attempts.values()) != {1}:
        raise ValueError("Incomplete or repeated collection")
    canary = read(ROOT/"canary_check.json")
    costs = []
    for i,(key, args) in enumerate(tasks):
        reserve, reply = ledger[2*i:2*i+2]
        record = load_record(ROOT/"claude"/(key+".json"), key, args)
        raw = read(ROOT/"sonnet_responses"/(key+"-1.json"))
        call = record["call"]
        if (reserve["kind"] != "reserve" or reply["kind"] != "reply"
                or reserve["task"] != key or reply["task"] != key
                or reserve["request"] != reply["request"] or reserve["reserve"] != RESERVE
                or reserve["counted_input"] != call["counted_input_tokens"]
                or reserve["cumulative"] > BOUND or reply["cumulative"] > BOUND
                or reply["attempt"] != 1 or reply["stop"]):
            raise ValueError("Pilot D accounting mismatch")
        if not i and (digest(record) != canary["record_sha256"] or reply["cost"]/SCALE != canary["spent_usd"]):
            raise ValueError("First receipt changed")
        usage = raw["usage"]
        costs.append(dict(key=key, status=record["status"], model=raw["model"],
                          stop=raw["stop_reason"], input_tokens=usage["input_tokens"],
                          output_tokens=usage["output_tokens"],
                          thinking=usage.get("output_tokens_details",{}).get("thinking_tokens"),
                          cache_read=usage.get("cache_read_input_tokens",0),
                          cache_write=usage.get("cache_creation_input_tokens",0),
                          generation_seconds=reply["seconds"], client_seconds=call["runtime_seconds"],
                          usd=reply["cost"]/SCALE, cumulative_usd=reply["cumulative"]/SCALE))
    return dict(usd=spent/SCALE, unspent_usd=(BOUND-spent)/SCALE, attempts=n, pending=len(pending),
                stop_reasons=dict(Counter(c["stop"] for c in costs)), receipts=costs)


def difference(rows, outcome):
    """Exploratory paired differences on the common cohort, grouped by base patient."""
    groups = defaultdict(list)
    for left, right in rows:
        groups[left["patient"]].append(int(outcome(right)) - int(outcome(left)))
    if not groups:
        return None
    units = list(groups.values())
    rng = Random(42)
    def mean(values):
        return sum(map(sum, values))/sum(map(len, values))
    distribution = sorted(mean(rng.choices(units, k=len(units))) for _ in range(10000))
    return dict(n=len(rows), patients=len(units), estimate=mean(units),
                percentile95=[distribution[249],distribution[9749]])


def compare(local, claude):
    common = matched(local, claude)
    pairs = [(a,b) for a,b in zip(local["rows"],claude["rows"],strict=True)
             if a["generated"] and b["generated"]]
    def correct(r, arm):
        return r["arms"][arm]["action"] == r["reference"]["action"]
    def joint(r):
        return (correct(r,"raw") and r["grounded"]
                and r["generated"]["proposal"]["target_state"] == r["reference"]["state"]
                and r["arms"]["raw"]["classes"] == r["reference"]["classes"])
    endpoints = dict(raw_route=lambda r: correct(r,"raw"), full_route=lambda r: correct(r,"full"),
                     route_gain=lambda r: int(correct(r,"full"))-int(correct(r,"raw")),
                     state=lambda r: r["generated"]["proposal"]["target_state"] == r["reference"]["state"],
                     grounded=lambda r: r["grounded"], joint=joint)
    effects = {k: difference(pairs,f) for k,f in endpoints.items()}
    models = {}
    for i, provider in enumerate(("local","claude")):
        rows = [pair[i] for pair in pairs]
        changes = {"corrected": [], "introduced": [], "still_wrong": [], "still_correct": []}
        for r in rows:
            tag = {(True,True): "still_correct", (True,False): "introduced",
                   (False,True): "corrected", (False,False): "still_wrong"}
            changes[tag[correct(r,"raw"),correct(r,"full")]].append(r["key"])
        models[provider] = dict(matched_grounded=sum(r["grounded"] for r in rows),
                                matched_joint=sum(joint(r) for r in rows), route_changes=changes)
    return dict(overlap=common["overlap"], models=models, claude_minus_local=effects)


def audit():
    verify_lock()
    accounting = audit_spend()
    checked = []
    for provider in ("local","claude"):
        metrics = score(provider, read(ROOT/(provider+"_audit.json")))
        # The frozen scorer reads Ollama done_reason. Its absent Anthropic key
        # becomes the string "null" on disk. Verify the serialized form exactly
        # and report actual Anthropic stop_reason from the original receipts.
        if json.loads(json.dumps(metrics, allow_nan=False)) != read(ROOT/(provider+"_metrics.json")):
            raise ValueError("Archived metrics changed")
        checked.append(metrics)
    if matched(*checked) != read(ROOT/"comparison/matched.json"):
        raise ValueError("Matched results differ")
    return dict(accounting=accounting, paired=compare(*checked))


if __name__ == "__main__":
    write_new(ROOT/"comparison/accounting_and_effects.json", audit())
