"""Offline comparison of two complete runs. Never infer or change reference labels."""
import argparse
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import quantiles
from research.pilot_design import CONFIG, read
from research.provenance import digest
from research.score_pilot_c import load_records, score
from research.portable_pilot import preflight
from research.verification_study import write_new


def paired(left, right):
    if any(left[k] != right[k] for k in ("protocol", "inputs")):
        raise ValueError("Different protocols")
    changes, diffs = {}, defaultdict(list)
    for a, b in zip(left["rows"], right["rows"], strict=True):
        if any(a[k] != b[k] for k in ("id", "patient", "reference", "target")):
            raise ValueError("Unpaired scenarios")
        for arm in ("B2", "B3", "full"):
            for key, reference in (("action","route"), ("evidence","evidence"), ("state","state")):
                expected = a["reference"][reference]
                field = arm + "_" + reference
                wins = [int((row[arm] or {}).get(key) == expected) for row in (a,b)]
                diffs[field].append((a["patient"], wins[1]-wins[0], a["id"]))
    cfg = read(CONFIG)
    for key, pairs in diffs.items():
        clusters = defaultdict(int)
        for patient, delta, _ in pairs:
            clusters[patient] += delta
        rng = Random(cfg["bootstrap_seed"])
        values = list(clusters.values())
        samples = [100*sum(rng.choices(values,k=len(values)))/len(pairs) for _ in range(cfg["bootstrap_samples"])]
        limits = quantiles(samples,n=40,method="inclusive")
        changes[key] = dict(change_pp=100*sum(values)/len(pairs), percentile95=[limits[0],limits[-1]],
                            gained=[case for _,d,case in pairs if d>0], lost=[case for _,d,case in pairs if d<0])
    return dict(protocol=left["protocol"], contrast="second minus first, patient-paired percentage points",
                first=left["provider"], second=right["provider"], changes=changes,
                metrics=[{k:r[k] for k in ("candidate","generated","calls","paired")} for r in (left,right)])


def masked_packet(folders, seed):
    """Keep the linkage file with the study coordinator. Release only the masked items."""
    inputs = dict(preflight())
    runs = [load_records(path) for path in folders]
    items = []
    for path, run in zip(folders,runs):
        for key, record in run.items():
            _, data, _, _ = inputs[key]
            evidence = {k:v for k,v in data.items() if k not in ("report_index", "exam_ids")}
            answer = record["output"]
            explanation = None
            if answer:
                explanation = (answer["explanation"] if "explanation" in answer else
                               {k:v["explanation"] for k,v in answer.items()})
            items.append((dict(evidence=evidence, explanation=explanation, judgment=None, rationale=None),
                          dict(provider=read(path/"start.json")["provider"]["model"], task=key,
                               response_sha256=digest(answer))))
    Random(seed).shuffle(items)
    review, linkage = {}, {}
    for i,(item,key) in enumerate(items,1):
        review[f"item-{i:03}"], linkage[f"item-{i:03}"] = item,key
    return review, linkage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first",type=Path,default=Path("results/radiology/pilot_c/local"))
    parser.add_argument("--second",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    a, b = score(args.first), score(args.second)
    if a["provider"] == b["provider"]:
        raise ValueError("Select distinct models")
    review, linkage = masked_packet([args.first,args.second],read(CONFIG)["bootstrap_seed"])
    args.output.mkdir(parents=True,exist_ok=False)
    write_new(args.output/"paired.json",paired(a,b))
    write_new(args.output/"masked.json",review)
    write_new(args.output/"coordinator_only.json",linkage)


if __name__ == "__main__":
    main()
