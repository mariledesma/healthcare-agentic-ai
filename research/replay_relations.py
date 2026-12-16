"""Reapply a deterministic evidence policy to archived inference, without another model call."""
import json
from pathlib import Path
from research.provenance import digest
from research.relations import assess
from research.replay_local_holdout import RecordedResponse
from research.verification_study import write_new


def replay_relations():
    directory = Path("results/radiology/relations_dev_v1")
    data = json.loads(Path("data/radiology/relations_dev.json").read_text())
    summary = json.loads((directory / "summary.json").read_text())
    if digest(data) != summary["dataset_sha256"]:
        raise ValueError("Development set changed")
    rows = []
    for patient, label, claim, texts in data:
        original = json.loads((directory / f"{patient}.json").read_text())
        saved = original.pop("sha256")
        if digest(original) != saved or original["expected"] != label:
            raise ValueError("Changed record or label")
        source = [{"event_id": f"e{i}", "text": t} for i, t in enumerate(texts)]
        client = RecordedResponse(original["result"]["call"])
        result = assess(claim, source, client)
        rows.append(dict(patient=patient, expected=label, original_sha256=saved,
                         original=original["result"]["classification"],
                         current=result["classification"], evidence=result["evidence"]))
    return dict(scope="Post hoc development replay, same responses. No new inference.", n=len(rows),
                original_correct=sum(r["original"] == r["expected"] for r in rows),
                current_correct=sum(r["current"] == r["expected"] for r in rows), rows=rows)


if __name__ == "__main__":
    write_new(Path("results/radiology/relations_dev_replay.json"), replay_relations())
