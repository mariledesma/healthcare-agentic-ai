"""Score provisional explanation judgments independently of the original references."""
from pathlib import Path
from research.pilot_design import read
from research.provenance import digest
from research.score_pilot_c import load_records, score, fraction


def audit(folder, annotation_path):
    decisions = read(annotation_path)
    records = load_records(folder)
    labels = decisions["items"]
    if set(labels) != set(records):
        raise ValueError("An assessment is needed for every scheduled item")
    for key, record in records.items():
        item = labels[key]
        if (item["response_sha256"] != digest(record["output"]) or type(item["pass"]) is not bool
                or not item["note"].strip() or (record["output"] is None and item["pass"])):
            raise ValueError("Invalid or unmatched assessment")
    result = dict(reviewer=decisions["reviewer"], rubric=decisions["rubric"], source=digest(decisions))
    rows = score(folder)["rows"]
    for arm in ("B2","B3","checker"):
        subset = [r for r in rows if r["id"]+"-"+arm in labels]
        def grounded(row):
            return labels[row["id"]+"-"+arm]["pass"]
        entry = dict(grounded=fraction(subset,grounded), failed=[r["id"] for r in subset if not grounded(r)])
        if arm != "checker":
            def joint(r):
                return grounded(r) and all(r[arm][k] == r["reference"][v] for k,v in
                                           (("state","state"),("evidence","evidence"),("action","route")))
            entry["joint"] = fraction(subset,joint)
        result[arm] = entry
    return result


if __name__ == "__main__":
    root = Path("results/radiology/pilot_c")
    print(audit(root/"local",Path("evaluation/pilot_c/local_explanation_review.json")))
