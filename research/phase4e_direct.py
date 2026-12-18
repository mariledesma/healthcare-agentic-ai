"""Apply the same frozen state verifier to both historical Pilot C generations."""
from argparse import ArgumentParser
from pathlib import Path

from research.phase4e_analysis import delta, read, digest, write_new, simple_tracker, citation_ok
from research.phase4c import verify_state
from research.phase4d_score import state_stats
from research.phase4b import verify_state as previous
from research.score_pilot_c import load_records, DATA
from research.sonnet_audit import accounting, ROOT


def compare():
    accounting(ROOT)
    output={}
    for provider in ("claude","local"):
        saved=load_records(ROOT/provider)
        values={"B2":[],"B3":[]}
        for row in read(DATA)["scenarios"]:
            case=row["case"]
            key=case["case_id"]
            for arm,rows in values.items():
                rec=saved[key+"-"+arm]
                answer=rec["output"]
                generated=None
                cite=None
                if answer:
                    p=dict(finding_id=case["finding_id"],target_state=answer["state"],evidence_ids=answer["citations"])
                    generated=dict(proposal=p,before=previous(case,p),after=verify_state(case,p))
                    cite=citation_ok(case,p)
                rows.append(dict(patient=case["patient_id"],key=key,reference=row["reference"],generated=generated,
                                 record_sha256=digest(rec),citation_pass=cite,tracker=simple_tracker(case)))
        def correct(r,i):
            return bool(r["generated"] and r["generated"]["proposal"]["target_state"]==r["reference"]["state"])
        def release(r,i):
            return correct(r,i) and r["generated"]["after"]["action"]=="accept"
        output[provider]=dict(rows=values,metrics={name:state_stats(rows) for name,rows in values.items()},
                              indexed_minus_direct_accuracy=delta(values["B3"],values["B2"],correct),
                              indexed_minus_direct_correct_release=delta(values["B3"],values["B2"],release))
    return output


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    write_new(p.parse_args().out,compare())
