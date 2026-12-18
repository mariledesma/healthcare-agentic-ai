"""Read-only model replay for Phase 4c. No credentials or transport are needed."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from research.phase4b import verify_candidate as previous
from research.phase4b import verify_state as previous_state
from research.phase4c import verify_candidate, verify_state
from research.phase4c_local import DATA, ROOT, manifest, request
from research.pilot_d import DATA as PILOT, ROOT as ARCHIVE, load_record, preflight, read
from research.pilot_d_audit import audit
from research.provenance import digest
from research.score_d import metrics, validate_record
from research.verification_study import write_new


def replay(row, record, archived=None):
    case, p, claims = row["case"], row["proposal"], row["claims"]
    answer = record["output"]
    old = previous(case, p, claims, answer)
    new = verify_candidate(case, p, claims, answer)
    if old["answer_sha256"] != new["answer_sha256"] or new["gate"]["proposal_sha256"] != digest(p):
        raise ValueError("Input drift")
    if archived is not None and (archived["arms"]["full"] != old or archived["reference"] != row["reference"]):
        raise ValueError("Archived result mismatch")
    generated = None
    raw = dict(action=None, classes=[])
    if answer:
        raw = dict(action=answer["action"], classes=([answer[k]["evidence"] for k in ("first","second")]
                                                    if claims else [answer["evidence"]]))
        proposal = dict(target_state=answer["state"],finding_id=case["finding_id"],
                        evidence_ids=answer["citations"])
        before, after = previous_state(case,proposal), verify_state(case,proposal)
        if before["proposal_sha256"] != after["proposal_sha256"]:
            raise ValueError("Generated assertion changed")
        if archived is not None and archived["generated"]["full"] != before:
            raise ValueError("Archive state mismatch")
        generated = dict(proposal=proposal, before=before, after=after)
    return dict(key=case["case_id"],patient=case["patient_id"],status=record["status"],
                reference=row["reference"],target=p["target_state"],operation=p.get("requested_operation"),
                generated=generated, arms=dict(raw=raw,before=old,after=new))


def summarize(rows):
    def states(arm):
        counts = Counter(correct=0, incorrect=0, correct_accepted=0, incorrect_accepted=0, unavailable=0)
        for r in rows:
            g = r["generated"]
            if g is None:
                counts["unavailable"] += 1
                continue
            label = "correct" if g["proposal"]["target_state"] == r["reference"]["state"] else "incorrect"
            counts[label] += 1
            if g[arm]["action"] == "accept":
                counts[label+"_accepted"] += 1
        return dict(counts)

    changed = {}
    for r in rows:
        a,b = (r["arms"][arm] for arm in ("before","after"))
        if any(a[k]!=b[k] for k in ("classes","action")):
            changed[r["key"]] = {k:[a[k],b[k]] for k in ("classes","action") if a[k]!=b[k]}
    return dict(n=len(rows), changes=changed, generated={a:states(a) for a in ("before","after")},
                candidates={a:metrics(rows,a) for a in ("raw","before","after")})


def archived_rows(provider):
    metrics_file = read(ARCHIVE/(provider+"_metrics.json"))
    checked = []
    for row, (key,args), old in zip(read(PILOT),preflight(),metrics_file["rows"],strict=True):
        rec = load_record(ARCHIVE/provider/(key+".json"),key,args)
        validate_record(rec,args,provider)
        checked.append(replay(row,rec,old))
    return checked


def local_rows():
    data = read(DATA)
    if data != manifest():
        raise ValueError("Development protocol drift")
    rows, calls = [], []
    for row in data["scenarios"]:
        key,args = request(row)
        record = load_record(ROOT/"local"/(key+".json"),key,args)
        validate_record(record,args,"local")
        calls.append(record["call"])
        rows.append(replay(row,record))
    usage = dict(attempts=len(calls), seconds=sum(c["runtime_seconds"] for c in calls),
                 median_seconds=median(c["runtime_seconds"] for c in calls),
                 reasons=dict(Counter(c.get("done_reason","unknown") for c in calls)),
                 missing_usage=sum(c.get("input_tokens") is None or c.get("output_tokens") is None for c in calls),
                 input_tokens=sum(c.get("input_tokens") or 0 for c in calls),
                 output_tokens=sum(c.get("output_tokens") or 0 for c in calls))
    return rows,usage


def evaluate():
    if audit() != read(ARCHIVE/"comparison/accounting_and_effects.json"):
        raise ValueError("Original Pilot D audit no longer matches")
    old = {provider:archived_rows(provider) for provider in ("local","claude")}
    common = set.intersection(*({r["key"] for r in items if r["generated"]} for items in old.values()))
    pilot = {provider:dict(rows=items, scheduled=summarize(items),
              matched=summarize([r for r in items if r["key"] in common])) for provider,items in old.items()}
    rows,usage = local_rows()
    files = [DATA,Path("prompts/phase4c.txt"),Path("evaluation/pilot_d/analysis_lock.json")]
    files.extend(Path("research")/(name+".py") for name in
                 ("claim_evidence","phase4c","phase4c_local","phase4c_replay","pilot_d_audit"))
    return dict(files={str(p):sha256(p.read_bytes()).hexdigest() for p in files}, pilot_d=pilot,
                development=dict(rows=rows,usage=usage,scheduled=summarize(rows),
                                 valid=summarize([r for r in rows if r["generated"]])),
                commercial_requests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    output = evaluate()
    write_new(args.out,output)
    print("Local usage", output["development"]["usage"])
    for name, group in [*output["pilot_d"].items(),("development",output["development"])]:
        print(name,group["scheduled"]["changes"])
