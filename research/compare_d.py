"""Paired comparison and masked reasoning packet for already collected Pilot D responses."""
import argparse
from pathlib import Path
from random import Random
from research.pilot_d import ROOT, load_record, preflight, read
from research.provenance import digest
from research.score_d import generated_metrics, metrics, score, verify_lock
from research.verification_study import write_new


def packet(providers):
    entries = []
    for provider in providers:
        for key, args in preflight():
            record = load_record(ROOT/provider/(key+".json"), key, args)
            if record["output"] is None:
                continue
            masked = dict(args[1], events=[{k:v for k,v in event.items() if k != "patient_id"}
                                           for event in args[1]["events"]])
            answer = record["output"]
            entries.append((dict(task=masked, answer=answer, grounded=None, reason=None),
                            dict(provider=provider, key=key, sha256=digest(answer))))
    Random(837).shuffle(entries)
    return tuple({f"item-{i:03}": row[j] for i,row in enumerate(entries, 1)} for j in (0, 1))


def agreement(a, b, providers):
    base, _ = packet(providers)
    disagreements = []
    for review in (a, b):
        if review.keys() != base.keys():
            raise ValueError("Incomplete packet")
        for key, item in review.items():
            if (dict(item, grounded=None, reason=None) != base[key] or type(item["grounded"]) is not bool
                    or not isinstance(item["reason"], str) or not item["reason"].strip()):
                raise ValueError("Incomplete judgment or evidence drift")
    for key in base:
        if a[key]["grounded"] != b[key]["grounded"]:
            disagreements.append(dict(key=key, reasons=[a[key]["reason"],b[key]["reason"]]))
    return dict(agreed=len(base)-len(disagreements), total=len(base), disagreements=disagreements)


def matched(a, b):
    if a["protocol"] != b["protocol"]:
        raise ValueError("Unmatched pilot protocols")
    keep, excluded = [], []
    for left, right in zip(a["rows"], b["rows"], strict=True):
        if any(left[k] != right[k] for k in ("key","patient","reference","target","operation")):
            raise ValueError("Unmatched scenarios")
        if left["generated"] and right["generated"]:
            keep.append((left,right))
        else:
            excluded.append(dict(key=left["key"], local=left["status"], claude=right["status"]))
    def endpoints(rows):
        return dict(generated=generated_metrics(rows), raw=metrics(rows,"raw"), full=metrics(rows,"full"))
    return dict(overlap=len(keep), unavailable=excluded,
                local=endpoints([x for x,_ in keep]), claude=endpoints([y for _,y in keep]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--reviews", nargs=2, type=Path)
    args = parser.parse_args()
    verify_lock()
    providers = ["local"] if args.local_only else ["local","claude"]
    if args.reviews:
        write_new(args.out, agreement(*map(read,args.reviews),providers))
    else:
        local = score("local")
        if not args.local_only:
            write_new(args.out/"matched.json", matched(local,score("claude")))
        masked, key = packet(providers)
        write_new(args.out/"review.json", masked)
        write_new(args.out/"coordinator_only.json", key)
