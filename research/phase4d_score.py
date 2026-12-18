"""Offline evaluation of Phase 4d. Only saved responses are permitted."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import median

from research.governance_c import citation_ok, simple_tracker
from research.phase4c_replay import replay
from research.phase4d_local import (BASE, FREEZE, LOCK, ROOT, checksum, digest, load_record,
                                    preflight, read, request, write_new)
from research.score_d import metrics, rate, validate_record

INPUT_SHA = "1ba55b897fe5e192e4606882cf83491829d5e776493eb7bee0bb1f42f1134f5c"
ARMS = ("raw","before","after")


def records():
    if checksum(LOCK) != INPUT_SHA:
        raise ValueError("Input lock changed")
    rows = preflight()
    planned = {r["case"]["case_id"] for r in rows}
    for folder in ("attempts","local"):
        if {p.stem for p in (ROOT/folder).glob("*.json")} != planned:
            raise ValueError("Incomplete or unexpected " + folder)
    for row in rows:
        key,args = request(row)
        if read(ROOT/"attempts"/(key+".json")) != dict(key=key,task=digest(args),attempt=1):
            raise ValueError("Unexpected reservation")
        record = load_record(ROOT/"local"/(key+".json"),key,args)
        validate_record(record,args,"local")
        yield row, args, record


def cluster_delta(rows, baseline):
    groups = defaultdict(list)
    for r in rows:
        target = r["reference"]["action"]
        groups[r["patient"]].append(int(r["arms"]["after"]["action"]==target)
                                    - int(r["arms"][baseline]["action"]==target))
    groups = list(groups.values())
    rng = Random(42)

    def mean(sample):
        return sum(map(sum,sample))/sum(map(len,sample))

    draws = sorted(mean(rng.choices(groups,k=len(groups))) for _ in range(10000))
    return dict(clusters=len(groups), estimate=mean(groups), percentile95=[draws[249],draws[9749]])


def state_stats(rows):
    available = [r for r in rows if r["generated"]]
    correct = [r for r in available if r["generated"]["proposal"]["target_state"]==r["reference"]["state"]]
    wrong = [r for r in available if r not in correct]

    def released(r,arm):
        if arm=="citation":
            return r["citation_pass"]
        return r["generated"][arm]["action"]=="accept"

    return dict(available=[len(available),len(rows)], correct=[len(correct),len(rows)],
                incorrect_ids=[r["key"] for r in wrong],
                tracker=rate(rows,lambda r:r["tracker"]==r["reference"]["state"]),
                by_gate={arm:dict(incorrect_released=rate(wrong,lambda r:released(r,arm)),
                                  correct_retained=rate(correct,lambda r:released(r,arm)),
                                  wrong_released_ids=[r["key"] for r in wrong if released(r,arm)],
                                  correct_withheld_ids=[r["key"] for r in correct if not released(r,arm)])
                         for arm in ("citation","before","after")})


def group_stats(rows):
    return dict(n=len(rows), generated=state_stats(rows),
                candidates={arm:metrics(rows,arm) for arm in ARMS},
                wrong_route_ids={a:[r["key"] for r in rows if r["arms"][a]["action"]!=r["reference"]["action"]]
                                 for a in ARMS},
                wrong_evidence_ids={a:[r["key"] for r in rows if r["arms"][a]["classes"]!=r["reference"]["classes"]]
                                    for a in ARMS})


def usage(calls):
    return dict(attempts=len(calls), statuses=dict(Counter(c["status"] for c in calls)),
                reasons=dict(Counter(c.get("done_reason","unreported") for c in calls)),
                client_seconds=sum(c["runtime_seconds"] for c in calls),
                median_seconds=median(c["runtime_seconds"] for c in calls),
                input_tokens=sum(c.get("input_tokens") or 0 for c in calls),
                output_tokens=sum(c.get("output_tokens") or 0 for c in calls),
                missing_usage=sum(c.get("input_tokens") is None or c.get("output_tokens") is None for c in calls),
                commercial_calls=0, commercial_usd=0)


def explain(rows, audit):
    valid = [r for r in rows if r["generated"]]
    if set(audit) != {r["key"] for r in valid}:
        raise ValueError("Explanation coverage mismatch")
    for r in valid:
        item = audit[r["key"]]
        if (item["answer_sha256"] != r["arms"]["after"]["answer_sha256"]
                or type(item["grounded"]) is not bool or not item["reason"].strip()):
            raise ValueError("Unbound or incomplete explanation audit")

    def grounded(r):
        return bool(r["generated"] and audit[r["key"]]["grounded"])

    def joint(r):
        return (grounded(r) and r["generated"]["proposal"]["target_state"]==r["reference"]["state"]
                and all(r["arms"]["raw"][k]==r["reference"][k] for k in ("classes","action")))

    return {name:dict(grounded=rate(group,grounded),joint=rate(group,joint))
            for name,group in (("scheduled",rows),("valid",valid))}


def evaluate(audit=None):
    rows, calls, masked = [], [], []
    for row,args,record in records():
        calls.append(record["call"])
        value = replay(row,record)
        generated = value["generated"]
        value.update(template=row["template"], cohort="text" if row["claims"] else "workflow",
                     tracker=simple_tracker(row["case"]),
                     citation_pass=citation_ok(row["case"],generated["proposal"]) if generated else None,
                     record_sha256=digest(record))
        rows.append(value)
        if generated:
            payload = dict(args[1],events=[{k:v for k,v in e.items() if k!="patient_id"} for e in args[1]["events"]])
            masked.append((dict(task=payload,answer=record["output"],grounded=None,reason=None),
                           dict(key=record["key"],answer_sha256=digest(record["output"]))))
    Random(1472).shuffle(masked)
    packet,linkage = ({f"review-{i:02}":pair[j] for i,pair in enumerate(masked,1)} for j in (0,1))
    result = dict(verifier=read(FREEZE)["commit"], inputs=checksum(LOCK), scorer=checksum(Path(__file__)),
                  usage=usage(calls), failures=[r["key"] for r in rows if not r["generated"]],
                  groups={name:group_stats(group) for name,group in
                          (("scheduled",rows),("valid",[r for r in rows if r["generated"]]),
                           ("text",[r for r in rows if r["cohort"]=="text"]),
                           ("workflow",[r for r in rows if r["cohort"]=="workflow"]))},
                  route_deltas={arm:cluster_delta(rows,arm) for arm in ("raw","before")}, rows=rows)
    if audit is not None:
        result["provisional_explanations"] = explain(rows,audit)
    return result,packet,linkage


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--audit",type=Path)
    args = parser.parse_args()
    data,packet,key = evaluate(read(args.audit) if args.audit else None)
    args.out.mkdir(parents=True,exist_ok=False)
    for name,value in (("metrics",data),("review",packet),("coordinator_only",key)):
        write_new(args.out/(name+".json"),value)
    print(data["usage"], data["failures"])
