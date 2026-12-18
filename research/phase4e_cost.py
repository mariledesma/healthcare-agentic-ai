"""Offline cost scenarios based on paid receipts, never an authorization or API client."""
from argparse import ArgumentParser
from pathlib import Path
from llm.sonnet_budget import RESERVE, SCALE
from research.phase4e_collect import ROOT, read
from research.pilot_d_audit import audit_spend
from research.verification_study import write_new


def estimates(receipts):
    total_input=sum(r["input_tokens"] for r in receipts)
    total_output=sum(r["output_tokens"] for r in receipts)
    n=len(receipts)
    if not n or any(r["cache_read"] or r["cache_write"] or r["thinking"] for r in receipts):
        raise ValueError("Use a comparable standard no-cache stratum")
    observed=(total_input*2+total_output*10)/1e6
    if abs(observed-sum(r["usd"] for r in receipts))>1e-8:
        raise ValueError("Rates do not match receipts")

    def project(calls):
        return dict(calls=calls,standard_usd=round(calls*observed/n,7),
                    batch_usd=round(calls*observed/n/2,7),synchronous_reservation_usd=calls*RESERVE/SCALE)
    return dict(reference_calls=n,observed_usd=observed,input_tokens=total_input,output_tokens=total_output,
                mean_usd=observed/n,locked_extension=project(64),scenarios=[
                    dict(patients=p,variants=2,repeats=repeats,arms=2,
                         **project(p*2*repeats*2)) for p in (8,50,100) for repeats in (1,3)])


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--completed-phase4e",action="store_true")
    options=p.parse_args()
    if options.completed_phase4e:
        from research.phase4e_collect import plan
        from research.phase4e_analysis import receipts
        rows=[dict(r,input_tokens=r["input"],output_tokens=r["output"]) for r in receipts(plan()[1])["calls"]]
    else:
        rows=audit_spend()["receipts"]
    write_new(options.out,estimates(rows))
