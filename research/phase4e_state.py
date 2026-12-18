"""Post hoc rules-only component and same-proposal RQ2 stress test."""
from argparse import ArgumentParser
from pathlib import Path

from research.phase4c import verify_state
from research.phase4e_analysis import rate, delta, read, write_new, digest
from research.phase4e_collect import ROOT, plan
from research.phase4b import resolve
from research.pilot_d import DATA
from research.temporal_study import ROSTER


def rule_state(case):
    # Deliberately independent of candidate, citations and model. Shared code with v6.
    scope=resolve(case,None,ROSTER)
    h=scope.history
    return h.state if h and h.report in h.active else None


def evaluate(sources, rows):
    results=[]
    for source,r in zip(sources,rows,strict=True):
        case=source["case"]
        if r["key"]!=case["case_id"] or source["reference"]!=r["reference"]:
            raise ValueError("Reference mismatch")
        record=dict(key=r["key"],patient=r["patient"],reference=r["reference"],
                    tracker=r["tracker"],rules=rule_state(case),generated=None,release={})
        g=r["generated"]
        if g:
            p=g["proposal"]
            gate=verify_state(case,p)
            if gate!=g["after"] or digest(p)!=gate["proposal_sha256"]:
                raise ValueError("Generated state replay changed")
            record.update(generated=p["target_state"],proposal_sha256=digest(p))
            instant=dict(case,events=[dict(e,recorded_at=e["occurred_at"]) for e in case["events"]])
            relaxed=verify_state(instant,p)
            assert relaxed["proposal_sha256"]==gate["proposal_sha256"]
            passes=gate["action"]=="accept"
            bypass=(gate["reason"]=="unsupported_transition" and not gate["missing"] and
                    not gate["ineligible"] and not gate["issues"] and not gate["recommendation"]["condition_pending"])
            no_confirmation=(gate["reason"]=="confirm_recorded_decision" and gate["proof_complete"])
            record["release"]=dict(raw=True,citation=r["citation_pass"],full=passes,
                                   no_recording=relaxed["action"]=="accept",no_target=passes or bypass,
                                   no_confirmation=passes or no_confirmation)
            record.update(proof=gate["proof_complete"],instant_proof=relaxed["proof_complete"],
                          reason=gate["reason"],instant_reason=relaxed["reason"])
        results.append(record)

    def right(r,field):
        return r[field]==r["reference"]["state"]

    good=[r for r in results if right(r,"generated")]
    wrong=[r for r in results if r["generated"] and not right(r,"generated")]
    expected=("raw","citation","full","no_recording","no_target","no_confirmation")
    def outcomes(arm):
        def keep(r):
            return r["release"][arm]
        return dict(incorrect_released=rate(wrong,keep),correct_retained=rate(good,keep),
                    wrong_ids=[r["key"] for r in wrong if keep(r)],
                    correct_withheld=[r["key"] for r in good if not keep(r)])
    return dict(rows=results,correct={field:rate(results,lambda r:right(r,field))
                                    for field in ("tracker","rules","generated")},
                rules_minus_model=delta(results,results,lambda r,i:right(r,("rules","generated")[i])),
                gates={arm:outcomes(arm) for arm in expected})


def study(commercial=False):
    rows,_=plan()
    result={}
    for name,sources in (("historical",read(DATA)),("local",rows[:24])):
        saved=read(ROOT/(name+".json"))
        result[name]={arm:evaluate(sources,values) for arm,values in saved["rows"].items()}
    if commercial:
        saved=read(ROOT/"comparison.json")
        for name,section in (("core",slice(24)),("challenges",slice(24,None))):
            result[name]={arm:evaluate(rows[section],saved["rows"][arm][section]) for arm in ("B2","B3")}
    return result


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--completed-phase4e",action="store_true")
    args=p.parse_args()
    write_new(args.out,study(args.completed_phase4e))
