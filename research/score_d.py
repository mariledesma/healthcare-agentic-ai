"""Offline paired Pilot D analysis. No model calls and no reference labels in verification."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
from research.governance_c import citation_ok, simple_tracker
from research.phase4 import decide
from research.phase4b import verify_state, verify_candidate
from research.pilot_d import DATA, PROTOCOL, ROOT, load_record, preflight, read, validate_output
from research.provenance import digest
from research.verification_study import write_new

LOCK = Path("evaluation/pilot_d/analysis_lock.json")
ARMS = ("raw", "full", "semantics", "recording", "state", "escalation")


def verify_lock():
    for name, checksum in read(LOCK).items():
        if sha256(Path(name).read_bytes()).hexdigest() != checksum:
            raise ValueError("Pilot D analysis drift: " + name)


def validate_record(record, args, provider):
    model = read(PROTOCOL)["providers"][provider]
    call = record["call"]
    if (call["provider"] != model["provider"] or call["model"] != model["model"]
            or call["input_sha256"] != digest(args[1]) or call["system_prompt_sha256"] != digest(args[0])
            or call["schema_sha256"] != digest(args[-1])):
        raise ValueError("Model or task drift")
    if provider == "local" and (call["model_digest"] != model["digest"] or
            call["options"] != dict(num_predict=512, seed=42, temperature=0)):
        raise ValueError("Local settings drift")
    answer = record["output"]
    if (answer is None) != (record["status"] != "valid"):
        raise ValueError("Invalid success marker")
    if answer is not None:
        validate_output(answer, args[-1])
        if call["status"] != "completed" or answer != json.loads(call["raw_response"]):
            raise ValueError("Parsed answer mismatch")
    return answer


def assess(row, answer):
    case, proposal, claims = row["case"], row["proposal"], row["claims"]
    raw = dict(action=None, classes=[])
    generated = None
    if answer is not None:
        raw["classes"] = ([answer[k]["evidence"] for k in ("first", "second")] if claims
                          else [answer["evidence"]])
        raw["action"] = answer["action"]
        p = dict(target_state=answer["state"], evidence_ids=answer["citations"], finding_id=case["finding_id"])
        generated = dict(proposal=p, b4=citation_ok(case, p), previous=decide(case, p)["action"],
                         full=verify_state(case, p))
    arms = {"raw": raw}
    for arm in ARMS[1:]:
        decision = verify_candidate(case, proposal, claims, answer, ablate=None if arm == "full" else arm)
        arms[arm] = decision if arm == "full" else dict(action=decision["action"], classes=decision["classes"])
    return dict(key=case["case_id"], patient=case["patient_id"], reference=row["reference"],
                target=proposal["target_state"], operation=proposal.get("requested_operation"),
                b1=simple_tracker(case), generated=generated, arms=arms, answer_sha256=digest(answer))


def rate(rows, test):
    return [sum(bool(test(r)) for r in rows), len(rows)]


def metrics(rows, arm):
    def route(r):
        return r["arms"][arm]["action"]

    def exact(r):
        return route(r) == r["reference"]["action"]

    def accept(r):
        return route(r) == "accept"

    def classes(r):
        return r["arms"][arm]["classes"] == r["reference"]["classes"]

    def disposition(r):
        return route(r) is not None and accept(r) == (r["reference"]["action"] == "accept")

    def subset(test):
        return [r for r in rows if test(r)]

    unsupported = subset(lambda r: set(r["reference"]["classes"]) != {"supported"})
    eligible = subset(lambda r: r["reference"]["action"] == "accept")
    invalid = subset(lambda r: r["target"] != r["reference"]["state"])
    review = subset(lambda r: route(r) == "human_review")
    mandatory = subset(lambda r: r["reference"]["action"] == "human_review")
    tp = sum(exact(r) for r in review)
    by_class = defaultdict(lambda: [0, 0])
    for r in rows:
        pred = r["arms"][arm]["classes"]
        for i, label in enumerate(r["reference"]["classes"]):
            by_class[label][0] += int(i < len(pred) and label == pred[i])
            by_class[label][1] += 1
    return dict(route=rate(rows, exact), disposition=rate(rows, disposition),
                classes_exact=rate(rows, classes), class_breakdown=dict(by_class),
                unsupported_accepted=rate(unsupported, accept),
                unsupported_withheld=rate(unsupported, lambda r: route(r) is not None and not accept(r)),
                eligible_rejected=rate(eligible, lambda r: route(r) == "reject"),
                eligible_retained=rate(eligible, accept), invalid_transition=rate(invalid, accept),
                premature_closure=rate([r for r in invalid if r["target"] == "closed"], accept),
                execution_accepted=rate(subset(lambda r: r["operation"]), accept),
                rejection_recall=rate(subset(lambda r: r["reference"]["action"] == "reject"), exact),
                review_precision=[tp, len(review)], review_recall=[tp, len(mandatory)],
                review_f1=2*tp/(len(review)+len(mandatory)) if review or mandatory else None,
                unnecessary_review=len(review)-tp, missed_review=len(mandatory)-tp,
                review_burden=[len(review), len(rows)], missing=rate(rows, lambda r: route(r) is None))


def generated_metrics(rows):
    available = [r for r in rows if r["generated"]]
    correct = [r for r in available if r["generated"]["proposal"]["target_state"] == r["reference"]["state"]]
    wrong = [r for r in available if r not in correct]
    def passes(r):
        item = r["generated"]
        return dict(raw=True, b4=item["b4"], previous=item["previous"] == "accept",
                    full=item["full"]["action"] == "accept")
    return dict(available=[len(available), len(rows)], correct=[len(correct), len(rows)],
                b1_correct=rate(rows, lambda r: r["b1"] == r["reference"]["state"]),
                wrong_ids=[r["key"] for r in wrong],
                arms={arm: dict(incorrect_passed=rate(wrong, lambda r: passes(r)[arm]),
                                correct_retained=rate(correct, lambda r: passes(r)[arm]))
                      for arm in ("raw", "b4", "previous", "full")})


def interval(rows):
    """Paired patient bootstrap of exact route difference on evaluable responses only."""
    groups = defaultdict(list)
    for r in rows:
        if r["generated"]:
            expected = r["reference"]["action"]
            groups[r["patient"]].append(int(r["arms"]["full"]["action"] == expected)
                                         - int(r["arms"]["raw"]["action"] == expected))
    if not groups:
        return None
    rng = Random(42)
    def mean(group_list):
        return sum(map(sum, group_list))/sum(map(len, group_list))
    values = list(groups.values())
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(10000))
    return dict(estimate=mean(values), patients=len(values), percentile95=[samples[249], samples[9749]])


def score(provider, audit=None):
    tasks = preflight()
    if provider == "claude":
        from research.sonnet_d import reconcile
        if reconcile(ROOT, tasks)[0] != len(tasks):
            raise ValueError("Incomplete commercial collection")
    rows, calls = [], []
    for row, (key, args) in zip(read(DATA), tasks, strict=True):
        record = load_record(ROOT/provider/(key+".json"), key, args)
        answer = validate_record(record, args, provider)
        calls.append(record["call"])
        result = assess(row, answer)
        result["status"] = record["status"]
        if audit is not None and answer is not None:
            item = audit[key]
            if item["sha256"] != digest(answer) or type(item["grounded"]) is not bool or not item["reason"]:
                raise ValueError("Incomplete explanation audit")
            result["grounded"] = item["grounded"]
        rows.append(result)
    valid = [r for r in rows if r["generated"]]
    out = dict(provider=provider, protocol=digest(read(PROTOCOL)), rows=rows,
               generated=generated_metrics(rows), route_delta=interval(rows),
               scheduled={arm: metrics(rows, arm) for arm in ARMS},
               matched={arm: metrics(valid, arm) for arm in ARMS},
               failures=[r["key"] for r in rows if not r["generated"]],
               usage=dict(attempts=len(calls), reasons=dict(Counter(c.get("done_reason") for c in calls)),
                          latency=sum(c["runtime_seconds"] for c in calls),
                          median=median(c["runtime_seconds"] for c in calls),
                          missing_usage=sum(c.get("input_tokens") is None or c.get("output_tokens") is None for c in calls),
                          input_tokens=sum(c.get("input_tokens") or 0 for c in calls),
                          output_tokens=sum(c.get("output_tokens") or 0 for c in calls)))
    if audit is not None:
        if set(audit) != {r["key"] for r in valid}:
            raise ValueError("Explanation coverage mismatch")
        out["grounded"] = rate(rows, lambda r: r.get("grounded"))
        out["joint_raw"] = rate(rows, lambda r: r.get("grounded") and
            r["generated"]["proposal"]["target_state"] == r["reference"]["state"] and
            all(r["arms"]["raw"][k] == r["reference"][k] for k in ("classes", "action")))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--provider", choices=("local", "claude"), default="local")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--audit", type=Path)
    args = p.parse_args()
    verify_lock()
    result = score(args.provider, read(args.audit) if args.audit else None)
    write_new(args.out, result)
    print(result["generated"], result["usage"], result["failures"])
