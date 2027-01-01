"""Non-network schema and availability checks on approved offline folders only."""
from datetime import datetime
from collections import Counter
from research.clinical_local import private, table, visibility


def inventory(root, dataset, cutoff=None):
    if dataset=="radnli":
        splits={}
        for split in ("dev","test"):
            path=private(root,"radnli_"+split+"_v1.jsonl")
            splits[split]=path.is_file() and path.stat().st_size>0
        return splits  # Never read test labels to check availability.
    if dataset!="mimic" or not isinstance(cutoff,datetime):
        raise ValueError("Expected mimic and a local cutoff")
    counts=Counter()
    for r in table(root,"radiology","subject_id hadm_id note_id note_type charttime storetime text"):
        counts[visibility(r,cutoff)]+=1
    for r in table(root,"radiology_detail","subject_id note_id field_name field_value"):
        counts["detail_rows"]+=1
        if r["field_name"] in ("parent_note_id","addendum_note_id"):
            counts["lineage_candidates"]+=1
    for _ in table(root,"poe","subject_id hadm_id poe_id ordertime order_type"):
        counts["orders_unknown_availability"]+=1
    return dict(counts)


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("dataset",choices=["mimic","radnli"])
    p.add_argument("--cutoff",type=datetime.fromisoformat)
    args=p.parse_args()
    data=inventory(args.root,args.dataset,args.cutoff)
    with private(args.root,args.dataset+".inventory.json").open("x") as out:
        json.dump(data,out)
