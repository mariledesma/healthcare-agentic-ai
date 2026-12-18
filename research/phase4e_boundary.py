"""Development-only counterfactual checks of the frozen proof, independent of generation."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from argparse import ArgumentParser

from research.phase4c import verify_state
from research.provenance import digest
from research.radiology import timestamp
from research.temporal_study import event, standard, scenario, time_at
from research.verification_study import write_new


def probes():
    paths={"internal":standard(),"external":standard(),"alternative":[
        event("r","report",0,version=1,text="Incidental lesion flagged for assessment."),
        event("own","assigned",1),event("rec","recommendation",2),
        event("res","no_followup",8,reason="Responsible clinician decided against further testing."),
        event("auth","closure_authorized",9,resolution_id="res")]}
    paths["external"][5]=event("scan","external_confirmed",5,external_record_id="import-1")
    for name,base in paths.items():
        def build(factor,events,expected,rule):
            row=scenario("E-time-"+name,"timing_sensitivity",events,"closed",None)
            return dict(path=name,intervention=factor,case=row["case"],proposal=row["proposal"],
                        expected_proof=expected,rationale=rule)
        for e in base[:-1]:
            moment=9 if e["kind"] in {"resolution","no_followup"} else 8
            for offset in (-1,0,1):
                at=(timestamp(time_at(moment))+timedelta(seconds=offset)).isoformat()
                changed=[dict(x,recorded_at=at) if x==e else x for x in base]
                yield build(f'{e["event_id"]}@{offset:+d}s',changed,offset<=0,
                            "Every dependency must be visible no later than its first decision signature.")
        for issue in ("without_signature","cross_patient","different_finding","wrong_signer","broken_resolution_link"):
            events=deepcopy(base)
            if issue=="without_signature":
                events.pop()
            elif issue=="different_finding":
                events[-1]["finding_id"]="second"
            elif issue=="wrong_signer":
                events[-1]["actor_id"]="p2"
            elif issue=="broken_resolution_link":
                events[-1]["resolution_id"]="not-present"
            row=build(issue,events,False,"A signature must exist and bind patient, finding, owner and resolution.")
            if issue=="cross_patient":
                row["case"]["events"][-1]["patient_id"]="E-unrelated"
            yield row
        if name!="alternative":
            for kind in ("order","performed","external_confirmed","acknowledged","reviewed","resolution","scheduled"):
                if not any(e["kind"]==kind for e in base):
                    continue
                yield build("omit_"+kind,[e for e in base if e["kind"]!=kind],kind=="scheduled",
                            "Booking is optional. The other elements of this examination path are required.")


def run():
    output=[]
    for row in probes():
        def check(instant):
            case=row["case"]
            if instant:
                case=dict(case,events=[dict(e,recorded_at=e["occurred_at"]) for e in case["events"]])
            try:
                gate=verify_state(case,row["proposal"])
            except ValueError as err:
                if str(err)!="Cross-patient evidence":
                    raise
                return dict(proof=False,route="input_error",reason=str(err))
            if gate["execution_performed"] or gate["message_sent"]:
                raise AssertionError("Clinical execution")
            return dict(proof=gate["proof_complete"],route=gate["action"],reason=gate["reason"],
                        unavailable=[s["unavailable_at_signature"] for s in gate["timeline"]["signatures"]])
        output.append(dict(row,sha256=digest(row),full=check(False),instant=check(True)))
    def score(arm):
        good=[r for r in output if r["expected_proof"]]
        bad=[r for r in output if not r["expected_proof"]]
        return dict(verified_valid=[sum(r[arm]["proof"] for r in good),len(good)],
                    verified_invalid=[sum(r[arm]["proof"] for r in bad),len(bad)],
                    accepted_closed=[sum(r[arm]["route"]=="accept" for r in output),len(output)],
                    mismatches=[(r["path"],r["intervention"]) for r in output if r["expected_proof"]!=r[arm]["proof"]])
    return dict(n=len(output),full=score("full"),instant=score("instant"),rows=output)


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--out",required=True,type=Path)
    write_new(parser.parse_args().out,run())
