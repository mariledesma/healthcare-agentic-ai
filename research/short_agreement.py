"""Run privately on independently completed packets."""
import json
from pathlib import Path
from research.short_review import kappa

OPTIONS=dict(support="supported insufficient contradicted conflicting outdated",
             route="accept reject clarify human_review",decision="yes no",
             citations="yes no",justification="yes no")


def agreement(original,completed):
    ratings=[]
    for reader in (1,2):
        filename=f"reader{reader}.json"
        index=json.loads((original/f"private{reader}.json").read_text())
        template={x["id"]:x for x in json.loads((original/filename).read_text())}
        result={}
        for row in json.loads((completed/filename).read_text()):
            code=row["id"]
            blank=template.pop(code)
            if dict(row,ratings=blank["ratings"])!=blank or row["ratings"].keys()!=blank["ratings"].keys():
                raise ValueError("Changed stimulus")
            values=row["ratings"]
            if not (isinstance(values["basis"],str) and values["basis"].strip()
                    and isinstance(values["evidence"],list) and set(values["evidence"])<=
                    {d["id"] for d in row["case"]["sources"]}):
                raise ValueError("Missing basis or invalid evidence")
            for k in OPTIONS.keys() & values.keys():
                if values[k] not in OPTIONS[k].split()+["missing","unevaluable"]:
                    raise ValueError("Invalid rating")
            result[index[code]]=values
        if template or len(index)!=len(result):
            raise ValueError("Incomplete reader")
        ratings.append(result)
    a,b=ratings
    if a.keys()!=b.keys():
        raise ValueError("Mismatched items")
    report={}
    for axis in sorted(OPTIONS.keys() & next(iter(a.values())).keys()):
        pairs=[(a[i][axis],b[i][axis]) for i in a]
        valid=[p for p in pairs if set(p)<=set(OPTIONS[axis].split())]
        report[axis]=dict(total=len(pairs),excluded=len(pairs)-len(valid),agreement=kappa(valid),
                          adjudicate=[i for i in a if a[i][axis]!=b[i][axis] or a[i][axis] in ("missing","unevaluable")])
    return report


if __name__=="__main__":
    import sys
    print(json.dumps(agreement(*(Path(p) for p in sys.argv[1:])),indent=2))
