"""Offline, append-only Phase 4 replay. Never contacts a model or reads reserved cases."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random

from research.governance_c import decide as previous
from research.phase4 import decide
from research.phase4_cases import DATA, examples
from research.phase4_local import FOLDER, tasks
from research.pilot_design import DATA as PILOT, CONFIG, SCHEMA, read, validate_output
from research.pilot_integrity import verify_analysis
from research.provenance import digest
from research.radiology import timestamp
from research.score_pilot_c import Replay, load_records, score
from research.temporal_study import development, ROSTER
from research.verification_study import write_new

BASE = Path("results/radiology/pilot_c")
ROOT = Path("results/radiology/phase4")


def generated(case, answer):
    return dict(finding_id=case["finding_id"],target_state=answer["state"],evidence_ids=answer["citations"])


def count_proposals(rows, arm):
    result = Counter()
    for row in rows:
        if row["proposal"] is None:
            result["unavailable"] += 1
            continue
        group = "correct" if row["proposal"]["target_state"] == row["reference"]["state"] else "incorrect"
        result[group] += 1
        result[group+"_"+row[arm]["action"]] += 1
    return dict(result)


def pilot(provider):
    # Reconstruct from raw records and verify the archived scores before comparison.
    archived = score(BASE/provider)
    if archived != read(BASE/(provider+"_metrics.json")):
        raise ValueError("Pilot C replay mismatch")
    records = load_records(BASE/provider)
    rows = []
    for source,old in zip(read(PILOT)["scenarios"],archived["rows"],strict=True):
        case, cid = source["case"],old["id"]
        checker = records.get(cid+"-checker")
        fixed = decide(case,source["proposal"],client=Replay(checker) if checker else None)
        fixed.pop("semantic")  # Raw outputs and source records remain in Pilot C.
        answer = records[cid+"-B3"]["output"]
        proposal = before = after = None
        if answer is not None:
            proposal = generated(case,answer)
            if proposal != old["generated"]["proposal"] or digest(proposal)!=old["generated"]["sha256"]:
                raise ValueError("Original generated assertion changed")
            before = old["generated"]["full"]
            after = decide(case,proposal)
            if after["proposal_sha256"]!=before["proposal_sha256"]:
                raise ValueError("Different proposals in paired comparison")
        rows.append(dict(case=cid,reference=source["reference"],proposal=proposal,before=before,
                         after=after,fixed=fixed))
    return dict(n=len(rows),before=count_proposals(rows,"before"),after=count_proposals(rows,"after"),
                changed=[r["case"] for r in rows if r["proposal"] and r["before"]["action"]!=r["after"]["action"]],
                fixed_routes=sum(r["fixed"]["action"]==r["reference"]["route"] for r in rows),
                fixed_evidence=sum(r["fixed"]["evidence"]==r["reference"]["evidence"] for r in rows),rows=rows)


def local(rows):
    records=[]
    expected=read(CONFIG)["providers"]["local"]
    for key,args in tasks():
        row=rows[key]
        record=read(FOLDER/(key+".json"))
        answer,call=record["output"],record["call"]
        if (record["task"]!=digest(args) or record["key"]!=key or call["provider"]!="ollama"
                or call["model"]!=expected["model"] or call.get("model_digest")!=expected["digest"]
                or call["system_prompt_sha256"]!=digest(args[0]) or call["input_sha256"]!=digest(args[1])
                or call["schema_sha256"]!=digest(args[-1]) or call["options"]!=dict(
                    seed=expected["seed"],temperature=expected["temperature"],num_predict=512)):
            raise ValueError("Local task provenance mismatch")
        p = before = after = None
        if answer is not None:
            validate_output(answer,SCHEMA)
            if answer!=json.loads(call["raw_response"]) or record["status"]!="valid":
                raise ValueError("Local response mismatch")
            p=generated(row["case"],answer)
            before=previous(row["case"],p)
            after=decide(row["case"],p)
        # The authored operation belongs to the fixed candidate only. Never copy it
        # into a generated state assertion or credit the gate for a model decision.
        candidate=decide(row["case"],row["proposal"])
        records.append(dict(case=key,reference=row["reference"],proposal=p,before=before,after=after,
                            candidate=candidate,raw_evidence=answer["evidence"] if answer else None,
                            response_sha256=digest(record),raw_route=answer["action"] if answer else None,
                            elapsed=call["runtime_seconds"],input_tokens=call.get("input_tokens"),
                            output_tokens=call.get("output_tokens")))
    return dict(n=len(records),failed=[r["case"] for r in records if not r["proposal"]],
                candidate_routes=sum(r["raw_route"]==r["reference"]["route"] for r in records),
                verified_candidate_routes=sum(r["candidate"]["action"]==r["reference"]["route"] for r in records),
                before=count_proposals(records,"before"),after=count_proposals(records,"after"),
                totals={k:sum(r[k] or 0 for r in records) for k in ("elapsed","input_tokens","output_tokens")},
                rows=records)


def evaluate():
    verify_analysis()
    dataset=read(DATA)["scenarios"]
    if dataset!=examples():
        raise ValueError("Development data changed")
    rows={r["key"]:r for r in dataset}
    development_results=[]
    for key,r in rows.items():
        d=decide(r["case"],r["proposal"])
        ref=r["reference"]
        development_results.append(dict(key=key,reference=ref,result=d,
                                        state_match=d["state"]==ref["state"],route_match=d["action"]==ref["route"]))
    legacy=development()
    return dict(scope="Development and post hoc offline replay only. No independent evaluation.",
                data_sha256=digest(dataset),prior_pilot="5950363",n=len(dataset),
                patients=len({r["case"]["patient_id"] for r in dataset}),
                states=sum(r["state_match"] for r in development_results),
                routes=sum(r["route_match"] for r in development_results),
                legacy_routes=[sum(decide(r["case"],r["proposal"])["action"]==r["expected"] for r in legacy),len(legacy)],
                development=development_results,pilot={name:pilot(name) for name in ("local","claude")},
                smoke=local(rows))


def review_packet():
    """Separate reviewer materials from the coordinator's reference and prediction key."""
    rows=read(DATA)["scenarios"]
    Random(422).shuffle(rows)
    masked,link={},{}
    for i,row in enumerate(rows,1):
        case=row["case"]
        events=[e for e in case["events"] if max(timestamp(e["recorded_at"]),timestamp(e["occurred_at"]))
                <= timestamp(case["as_of"])]
        label=f"item-{i:03}"
        # Strip mnemonic patient identifiers that might reveal the scenario family.
        events=[{k:v for k,v in e.items() if k!="patient_id"} for e in events]
        masked[label]=dict(as_of=case["as_of"],finding=case["finding_id"],events=events,roster=ROSTER,
                           proposal=row["proposal"],expected_state=None,route=None,
                           required_citations=None,rationale=None,ambiguity=None)
        link[label]=dict(key=row["key"],reference=row["reference"])
    return masked,link



if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    dest=parser.parse_args().out
    result=evaluate()
    masked,key=review_packet()
    dest.mkdir(parents=True,exist_ok=False)
    write_new(dest/"metrics.json",result)
    write_new(dest/"review_packet.json",masked)
    write_new(dest/"coordinator_only.json",key)
    for name,p in result["pilot"].items():
        print(name,{k:v for k,v in p.items() if k!="rows"})
    print("local smoke",{k:v for k,v in result["smoke"].items() if k!="rows"})
