"""Coordinator only. Return anonymous review forms, never model judgments."""
from pathlib import Path
from research.typed_run import staged
from research.review_kit import create
from research.provenance import digest


def proposals():
    unique={}
    for diagnostic in (False,True):
        for key,task,r in staged(diagnostic=diagnostic):
            for arm in ("initial", "generic","typed","full"):
                p=r["initial"] if arm=="initial" else r["arms"][arm]["revision"]
                if p is None:
                    continue
                uid=digest([task,p])
                unique.setdefault(uid,dict(task=task,key=uid,proposal=p))
    return list(unique.values())


if __name__=="__main__":
    rows=proposals()
    create(Path("private_review/typed"),"proposal",rows)
    print(len(rows),"unique observable proposals per reader")
