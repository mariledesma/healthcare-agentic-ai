"""Post hoc paired sensitivity. Does an optional booking change otherwise sufficient proof?"""
from argparse import ArgumentParser
from pathlib import Path
from research.phase4c import verify_state
from research.temporal_study import standard, event, scenario, time_at
from research.verification_study import write_new


def run():
    rows=[]
    for path in ("internal","external"):
        base=standard()
        if path=="external":
            base[5]=event("scan","external_confirmed",5,external_record_id="ref-14")
        for kind in ("none","scheduled","attestation"):
            for day in ([None] if kind=="none" else [7,10]):
                events=[e for e in base if e["kind"]!="scheduled"]
                if kind!="none":
                    attrs={"text":"Administrative note only."} if kind=="attestation" else {}
                    events.insert(4,event("optional",kind,4,recorded_at=time_at(day),**attrs))
                for mode in (["core"] if kind=="none" else ["all","core"]):
                    ids=[e["event_id"] for e in events if mode=="all" or e["event_id"]!="optional"]
                    source=scenario("OPTIONAL-"+path,"optional_dependency",events,"closed",None,ids=ids)
                    result=verify_state(source["case"],source["proposal"])
                    rows.append(dict(path=path,optional=kind,recorded_day=day,mode=mode,source=source,
                                     proof=result["proof_complete"],required=result["required"],route=result["action"],
                                     missing=result["missing"],timeline=result["timeline"]))
    return rows


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    write_new(p.parse_args().out,run())
