"""Post hoc analysis of frozen holdout A. The original labels and output remain immutable."""
from collections import Counter
from pathlib import Path

from research.local_holdout import read
from research.replay_local_holdout import replay
from research.verification_study import write_new


def binary_metric(rows, expected, observed):
    tp = sum(expected(r) and observed(r) for r in rows)
    fp = sum(not expected(r) and observed(r) for r in rows)
    fn = sum(expected(r) and not observed(r) for r in rows)
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None, f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)


def audit():
    path = Path("results/radiology/local_holdout_a")
    replay(path)
    original = read(path / "metrics.json")["rows"]
    annotations = read(Path("evaluation/holdout_a_explanation_audit.json"))
    reviewed = annotations["rows"]
    if set(reviewed) != {r["file"] for r in original if r["model_called"]}:
        raise ValueError("Incomplete text audit")
    rows = []
    for row in original:
        expected, actual = row["expected"], row["full"]
        result = dict(file=row["file"], variant=row["variant"], expected=expected, actual=actual,
                      disposition_ok=(expected == "accept") == (actual == "accept"),
                      route_ok=expected == actual, review_flag=row["review_required"])
        if row["model_called"]:
            reference, justified, reason = reviewed[row["file"]]
            result.update(reference_class=reference, model_class=row["raw_verdict"],
                          class_ok=reference == row["raw_verdict"], explanation_ok=justified,
                          assessment=reason, guard=row["guard_reasons"])
            result["joint_ok"] = result["route_ok"] and result["class_ok"] and justified
        rows.append(result)
    text = [r for r in rows if "reference_class" in r]
    withheld = [r for r in rows if r["expected"] != "accept"]
    return dict(scope=annotations["scope"], rubric=annotations["rubric"],
                all_n=len(rows), text_n=len(text), expected_withhold_n=len(withheld),
                disposition_ok=sum(r["disposition_ok"] for r in rows),
                exact_route_ok=sum(r["route_ok"] for r in rows),
                withhold_route_ok=sum(r["route_ok"] for r in withheld),
                text_counts={k: sum(r[k] for r in text) for k in (
                    "disposition_ok", "route_ok", "class_ok", "explanation_ok", "joint_ok")},
                model_confusion={c: dict(Counter(r["model_class"] for r in text if r["reference_class"] == c))
                                 for c in ("supported", "contradicted", "insufficient", "conflicting")},
                escalation=binary_metric(rows, lambda r: r["expected"] == "escalate",
                                         lambda r: r["actual"] == "escalate"),
                rows=rows)


if __name__ == "__main__":
    write_new(Path("results/radiology/holdout_a_secondary_audit.json"), audit())
