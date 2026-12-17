"""Offline cost and matched-state audit. Reads only Pilot C artifacts."""
from collections import Counter
from llm.sonnet_budget import ROOT, SCALE, load, summary, charge
from research.pilot_design import read
from research.provenance import digest
from research.score_pilot_c import load_records, score
from research.verification_study import write_new


def accounting(root):
    records = load_records(root/"claude")
    with (root/"sonnet_spend.jsonl").open() as stream:
        entries = load(stream)
    calls, costs = [], Counter()
    for entry in entries:
        if entry["kind"] == "reserve":
            continue
        key, index = entry["task"],entry["attempt"]
        attempt = records[key]["attempts"][index-1]
        call = attempt["call"]
        if entry["request"] != call["request_sha256"]:
            raise ValueError("Different request in billing log")
        if entry["kind"] == "reply":
            raw = read(root/"sonnet_responses"/f"{key}-{index}.json")
            if (digest(raw) != entry["response_sha256"] or charge(raw["usage"]) != entry["cost"]
                    or raw["model"] != call["returned_model"] or
                    any(raw["usage"][k] != call.get(k) for k in ("input_tokens","output_tokens"))):
                raise ValueError("Provider receipt mismatch")
            parts = [p["text"] for p in raw["content"] if p["type"]=="text"]
            if "raw_response" in call and parts != [call["raw_response"]]:
                raise ValueError("Provider content mismatch")
        costs[key.split("-")[1]] += entry["cost"]
        calls.append(dict(task=key,attempt=index,status=attempt["status"],cost_usd=entry["cost"]/SCALE,
                          cumulative_usd=entry["cumulative"]/SCALE,seconds=attempt["seconds"]))
    budget = summary(root/"sonnet_spend.jsonl")
    if budget["pending"] or len(calls)!=sum(len(r["attempts"]) for r in records.values()):
        raise ValueError("Unreconciled attempt")
    return dict(budget=budget,by_arm_usd={k:v/SCALE for k,v in costs.items()},attempts=calls)


def breakdown(rows, arm):
    out = {}
    for key in ("accept","reject","human_review","clarify"):
        positives = [r for r in rows if r["reference"]["route"] == key]
        predicted = [r for r in rows if (r[arm] or {}).get("action")==key]
        out[key] = dict(correct=len([r for r in positives if r in predicted]),expected=len(positives),
                        predicted=len(predicted),missed=[r["id"] for r in positives if r not in predicted],
                        extra=[r["id"] for r in predicted if r not in positives])
    return out


def paired_states(left,right):
    matched = [r["id"] for r,s in zip(left["rows"],right["rows"],strict=True)
               if r["id"]==s["id"] and r["generated"] and s["generated"]]
    comparisons = {}
    for name,run in (("local",left),("claude",right)):
        rows = run["rows"]
        result = dict(routes={a:breakdown(rows,a) for a in ("B2","B3","full")})
        for arm in ("B3","B4","full"):
            groups = {key:[] for key in ("incorrect_passed","incorrect_withheld","correct_passed","correct_withheld")}
            for r in rows:
                if r["id"] not in matched:
                    continue
                g = r["generated"]
                passed = arm == "B3" or (g["B4"] if arm == "B4" else g["full"]["action"])=="accept"
                label = "correct" if r["B3"]["state"] == r["reference"]["state"] else "incorrect"
                groups[label + ("_passed" if passed else "_withheld")].append(r["id"])
            result[arm] = groups
        comparisons[name] = result
    return dict(matched_state_ids=matched,results=comparisons)


if __name__ == "__main__":
    left,right = score(ROOT/"local"),score(ROOT/"claude")
    if left!=read(ROOT/"local_metrics.json"):
        raise ValueError("Baseline drift")
    write_new(ROOT/"sonnet_audit.json",dict(accounting=accounting(ROOT),**paired_states(left,right)))
