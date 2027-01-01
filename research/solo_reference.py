"""Author-only audit. No model calls, scoring or verifier-derived labels."""
from pathlib import Path
from datetime import datetime, timezone
import json
from research.primary_audit import inventory
from research.provenance import digest
from research.verification_study import write_new

BASE=Path("evaluation/solo")
WORK=Path("solo_work")
RULES=BASE/"rubric.md"
LOCK=BASE/"rubric_lock.json"
ROUTES={"supported":{"accept"},"insufficient":{"reject","clarify","human_review"},
        "contradicted":{"reject"},"conflicting":{"human_review"},"outdated":{"clarify","reject"}}


def identity():
    states,info=inventory()
    return dict(rubric=digest(RULES.read_text()),sources=digest(Path("docs/solo_sources.md").read_text()),
                states=digest(states),mapping=digest(info["links"]))


def checked():
    if identity()!=json.loads(LOCK.read_text()):
        raise ValueError("Reference identity changed")
    return inventory()[0]


def validate(rows):
    states={s["key"]:s["task"] for s in checked()}
    if len(rows)!=len(states):
        raise ValueError("Incomplete audit")
    labels={}
    for row in rows:
        key=row["key"]
        if key not in states or states.pop(key)!=row["task"]:
            raise ValueError("Duplicate or altered state")
        label=row["author"]
        ids={s["id"] for s in row["task"]["sources"]}
        evidence=label["evidence"]
        if (label["route"] not in ROUTES.get(label["support"],set()) or
                not isinstance(evidence,list) or not evidence or not set(evidence)<=ids or
                len(evidence)!=len(set(evidence)) or not label["basis"].strip() or
                not label["ambiguity"].strip() or label["resolved"] is not True):
            raise ValueError("Missing, inconsistent or unresolved label: "+key)
        labels[key]=label
    return labels


def prepare():
    rows=[dict(r,author=dict(support="",route="",evidence=[],basis="",ambiguity="",resolved=False))
          for r in checked()]
    write_new(WORK/"audit.json",rows)


def workbook():
    template=Path(__file__).with_name("solo_audit.html").read_text()
    rows=[dict(r,author=dict(support="",route="",evidence=[],basis="",ambiguity="",resolved=False))
          for r in checked()]
    WORK.mkdir(exist_ok=True)
    with (WORK/"author-final.html").open("x") as out:
        out.write(template.replace("ROUTES",json.dumps({k:sorted(v) for k,v in ROUTES.items()})).replace("DATASET",json.dumps(rows)).replace("POLICY",json.dumps(RULES.read_text())))


def check_export():
    labels=validate(json.loads((WORK/"author-audit.json").read_text()))
    print(len(labels),"source judgments complete. No label correctness assumed.")


def freeze():
    labels=validate(json.loads((WORK/"author-audit.json").read_text()))
    write_new(WORK/"reference.lock.json",dict(origin="single-author synthetic reference",identity=identity(),
              utc=datetime.now(timezone.utc).isoformat(),labels=labels,hash=digest(labels)))


if __name__=="__main__":
    import sys
    {"check":check_export,"prepare":prepare,"workbook":workbook,"lock-author-audit":freeze}[sys.argv[1]]()
