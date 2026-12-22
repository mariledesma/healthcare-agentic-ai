"""Offline only. No provider, web endpoint, credential loader or record logging."""
import argparse
import csv
import gzip
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("entailment", "contradiction", "neutral")
KINDS = "DOCUMENTED RECOMMENDED ACKNOWLEDGED ASSIGNED ORDERED SCHEDULED PERFORMED REVIEWED CLOSED".split()


def private(root, name):
    root = root.resolve(strict=True)
    path = root / name
    if (root.is_relative_to(ROOT) or ROOT.is_relative_to(root)
            or root.stat().st_mode & 0o077 or root.stat().st_uid != os.getuid()
            or any((p / ".git").exists() for p in (root, *root.parents))
            or path.resolve().parent != root or path.is_symlink()
            or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)):
        raise ValueError("Unsafe workspace")
    return path


def table(root, name, required):
    csv.field_size_limit(16_000_000)
    with gzip.open(private(root, name + ".csv.gz"), "rt", encoding="utf8", newline="") as f:
        rows = csv.DictReader(f)
        if not set(required.split()) <= set(rows.fieldnames or ()):
            raise ValueError("Unexpected schema")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError("Malformed row")
            yield row


def stamp(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def visibility(row, cutoff):
    try:
        chart, stored = map(stamp, (row["charttime"], row["storetime"]))
    except ValueError:
        return "unknown"
    if stored < chart:
        return "inconsistent"
    return "visible" if stored <= cutoff else "future"


def histories(root, subjects, cutoff):
    notes = {}
    quality = Counter()
    for r in table(root, "radiology", "subject_id hadm_id note_id note_type charttime storetime text"):
        if r["subject_id"] not in subjects:
            continue
        state = visibility(r, cutoff)
        quality[state] += 1
        if state != "visible":
            continue
        key = r["subject_id"], r["note_id"]
        if key in notes or not key[1]:
            raise ValueError("Ambiguous source")
        notes[key] = {k: r[k] for k in ("subject_id","hadm_id","note_id","note_type","charttime","storetime")}
        candidates = []
        for match in re.finditer(r"[^.\n]+", r["text"]):
            if re.search(r"incidental|nodule|opacity|lesion|mass|follow[ -]?up|recommend", match[0], re.I):
                candidates.append(dict(span=match.span(), text=match[0], finding=None,
                                       recommendation_candidate=bool(re.search(r"recommend|follow[ -]?up", match[0], re.I))))
        notes[key].update(candidates=candidates, occurred=None, exam=None, parents=[], exam_names=[],
                          events=dict.fromkeys(KINDS, "unknown"))
    for d in table(root, "radiology_detail", "subject_id note_id field_name field_value"):
        patient, child, value = d["subject_id"], d["note_id"], d["field_value"]
        field = d["field_name"]
        if field == "addendum_note_id":
            child, value = value, child
        row = notes.get((patient, child))
        if row and field == "exam_name":
            row["exam_names"].append(value)
        if row and field in ("parent_note_id", "addendum_note_id") and (patient, value) in notes:
            if value not in row["parents"]:
                row["parents"].append(value)
    for row in notes.values():
        row["lineage"] = ("candidate" if len(row["parents"]) == 1 and row["note_id"] not in row["parents"]
                          else "unresolved" if row["parents"] or row["note_type"] == "AR" else "original_candidate")
    # Orders lack independent record-availability times. Keep outside every as-of snapshot.
    orders = Counter()
    for r in table(root, "poe", "subject_id hadm_id poe_id ordertime order_type"):
        if r["subject_id"] in subjects:
            orders["unverified_availability"] += 1
    return dict(source="restricted-local", cutoff=str(cutoff), quality_offline_only=quality,
                order_inventory_offline_only=orders,
                notes=sorted(notes.values(), key=lambda r:(r["subject_id"],r["storetime"],r["note_id"])))


def adjudicate(notes, annotations, patient, finding, target):
    """Annotations are local reviewer hypotheses about source spans, never execution grants."""
    visible = {n["note_id"]: n for n in notes if n["subject_id"] == patient}
    active = {}
    for a in annotations:
        if (a["subject_id"], a["finding"], a["target"]) != (patient, finding, target):
            continue
        n = visible.get(a["note_id"])
        if not n:
            continue
        if not any(list(c["span"]) == a["span"] for c in n["candidates"]):
            raise ValueError("Unknown source span")
        if n["note_id"] in active or a["sign"] not in ("yes","no","unknown"):
            raise ValueError("Ambiguous assertion")
        active[n["note_id"]] = a
    retired = set()
    for key, a in active.items():
        parent = a.get("supersedes")
        if parent:
            if (visible[key]["parents"] != [parent] or parent not in active
                    or visible[parent]["storetime"] >= visible[key]["storetime"]
                    or a.get("authorized") is not True):
                return "insufficient"
            retired.add(parent)
    signs = {a["sign"] for k,a in active.items() if k not in retired}
    if {"yes","no"} <= signs:
        return "conflicting"
    if target not in ("DOCUMENTED","RECOMMENDED") or "unknown" in signs:
        return "insufficient"
    if "no" in signs:
        return "contradicted"
    if "yes" in signs:
        return "supported"
    return "insufficient"


def score(gold, predictions):
    if not gold or predictions.keys() - gold.keys():
        raise ValueError("Unexpected IDs")
    matrix = {k:dict.fromkeys((*LABELS,"invalid"),0) for k in LABELS}
    for key, label in gold.items():
        pred = predictions.get(key)
        matrix[label][pred if pred in LABELS else "invalid"] += 1
    metrics = {}
    for k, row in matrix.items():
        tp, actual, predicted = row[k], sum(row.values()), sum(r[k] for r in matrix.values())
        metrics[k] = dict(precision=[tp,predicted], recall=[tp,actual],
                          f1=2*tp/(actual+predicted) if actual+predicted else None)
    pos, neg, neutral = matrix.values()
    return dict(matrix=matrix, per_class=metrics, accuracy=[sum(matrix[k][k] for k in LABELS), len(gold)],
                macro_f1=sum(m["f1"] for m in metrics.values())/3 if all(sum(r.values()) for r in matrix.values()) else None,
                unsupported_accepted=[neg["entailment"]+neutral["entailment"],sum(neg.values())+sum(neutral.values())],
                supported_rejected=[pos["contradiction"]+pos["neutral"],sum(pos.values())],
                neutral_as_contradiction=[neutral["contradiction"],sum(neutral.values())])


def records(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def run(root, mode, split, cutoff):
    if mode == "history":
        ids = set(private(root,"subjects.txt").read_text().split())
        if not 1 <= len(ids) <= 50 or not all(i.isdecimal() for i in ids):
            raise ValueError("Invalid cohort")
        result = histories(root, ids, stamp(cutoff))
        name = "history.json"
    else:
        gold, inputs, predictions = {}, [], {}
        for r in records(private(root, f"radnli_{split}_v1.jsonl")):
            key = str(r["pair_id"])
            if key in gold or r["gold_label"] not in LABELS:
                raise ValueError("Invalid benchmark")
            gold[key] = r["gold_label"]
            inputs.append(dict(pair_id=key, premise=r["sentence1"], hypothesis=r["sentence2"]))
        if mode == "prepare":
            result = inputs
        else:
            for r in records(private(root, f"{split}.predictions.jsonl")):
                key = str(r["pair_id"])
                if key in predictions or r["split"] != split:
                    raise ValueError("Invalid prediction")
                predictions[key] = r["prediction"]
            result = score(gold, predictions)
        name = f"{split}.{mode}.json"
    with private(root,name).open("x") as out:
        json.dump(result,out,indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=["history","prepare","score"])
    parser.add_argument("--split", choices=["dev","test"], default="dev")
    parser.add_argument("--cutoff")
    parser.add_argument("--authorized-local", action="store_true", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        run(args.root,args.mode,args.split,args.cutoff)
    except Exception:
        raise SystemExit("Stopped. Check permissions, schema, input IDs and existing outputs.") from None
