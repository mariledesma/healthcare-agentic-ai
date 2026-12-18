"""Post hoc sensitivity and matched local diagnostic. Read-only replay."""
from argparse import ArgumentParser
from pathlib import Path
from research.phase4f_local import sample,validate_record
from research.phase4f_score import (read,ROOT,LOCK,load_record,frac,assess,extraction,outcomes,write_new,
                                    justification,digest,delta,analyze)


def study():
    m,_=analyze(read(ROOT/"audit.json"))
    if digest(m)!=digest(read(ROOT/"analysis/metrics.json")):
        raise ValueError("Changed primary analysis")
    cases={r["key"]:r for r in read(LOCK)["rows"]}
    matched=[]
    local=[]
    audit=read(ROOT/"local_audit.json")
    if set(audit)!={key for key,_ in sample()}:
        raise ValueError("Local audit roster mismatch")
    calls=[]
    for key,args in sample():
        r=load_record(ROOT/"local"/(key+".json"),key,args)
        if read(ROOT/"local_attempts"/(key+".json"))!=dict(key=key,task=digest(args)):
            raise ValueError("Local attempt mismatch")
        validate_record(r,args,"local")
        calls.append(r["call"])
        case=cases[key[:3]]
        local.append(assess(case,{"B3":r,"B2":{"output":None}}))
        matched.append(next(row for row in m["rows"] if row["key"]==key[:3]))
    report=dict(local_usage={k:sum(r[k] for r in calls) for k in ("runtime_seconds","input_tokens","output_tokens")})
    for name,rows,notes in (("local",local,audit),("sonnet",matched,read(ROOT/"audit.json"))):
        report[name]=dict(rows=rows,extraction=extraction(rows,"B3"),raw=outcomes(rows,"B3"),
                          governed=outcomes(rows,"full"),interpretation=justification(rows,"B3",notes))
    rows=m["rows"]
    clean=[r for r in rows if r["family"]!="predicate_qualifier"]
    report["exclude_actor_confound"]={a:outcomes(clean,a) for a in ("B1","B2","B3","full")}
    def binary(r,i):
        return (r["arms"][("full","B3")[i]].get("action")=="accept")== (r["reference"]["action"]=="accept")
    report["binary_gain"]=delta(rows,rows,binary)
    timing=[r for r in rows if r["family"] in {"preexisting_examination","assignment_at_signature",
                                              "optional_booking_late","source_permutation"}]
    report["timing"]={}
    for a in ("B1","B2","B3","full","no_time"):
        def exact(r,k):
            return r["arms"][a].get(k)==r["reference"][k]
        report["timing"][a]=dict(route=frac(timing,lambda r:exact(r,"action")),
                                 evidence=frac(timing,lambda r:exact(r,"label")),
                                 both=frac(timing,lambda r:exact(r,"action") and exact(r,"label")))
    report["binary"]={a:frac(rows,lambda r:(r["arms"][a].get("action")=="accept")==
                           (r["reference"]["action"]=="accept")) for a in ("B1","B2","B3","full","taxonomy")}
    report["extraction_errors"]={r["key"]:[e for e in r["extractions"]["B3"] if e not in r["reference"]["events"]]
                                 for r in rows if any(e not in r["reference"]["events"] for e in r["extractions"]["B3"])}
    return report


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    write_new(p.parse_args().out,study())
