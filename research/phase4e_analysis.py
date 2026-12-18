"""Offline component interventions on the same saved proposals. No live transport."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import median

from llm.sonnet_budget import SCALE, load, totals
from research.phase4e_collect import ROOT, checked, plan, read, load_record, validate_record
from research.phase4d_score import (ROOT as LOCAL, digest, write_new, records, replay, explain,
                                    group_stats, citation_ok, simple_tracker, metrics, rate)
from research.phase4c import verify_candidate


def brief(decision):
    return {k:decision[k] for k in ("action","classes","reason")}


def interventions(row, answer, full, raw):
    """Isolate narrow interventions. Policy counterfactuals are never executable."""
    case,p,claims=row["case"],row["proposal"],row["claims"]
    gate=full["gate"]
    if full["execution_performed"] or gate["message_sent"]:
        raise AssertionError("Unexpected actuation")
    b4=dict(raw)
    if raw["action"]=="accept":
        atoms=[answer[k] for k in ("first","second")] if claims else []
        tests=[p]+[dict(p,evidence_ids=a["citations"]) for a in atoms if a["evidence"]=="supported"]
        if not all(citation_ok(case,t) for t in tests):
            b4.update(action="clarify",reason="citation_absent")

    instant=dict(case,events=[dict(e,recorded_at=e["occurred_at"]) for e in case["events"]])
    recording=verify_candidate(instant,p,claims,answer)

    state=brief(full)
    if (gate["reason"]=="unsupported_transition" and not gate["missing"] and not gate["ineligible"]
            and not gate["issues"] and not gate["recommendation"]["condition_pending"] and not claims):
        state.update(action="accept",reason="target_equality_removed")

    semantic=brief(full)
    if claims:
        semantic.update(action=gate["action"],classes=["unscored"]*len(claims),reason="text_checks_removed")

    escalation=brief(full)
    if full["action"] in {"human_review","clarify"}:
        escalation.update(action="reject",reason="no_review_or_clarification")

    document={k:v for k,v in p.items() if k!="requested_operation"}
    clinical=verify_candidate(case,document,claims,answer)
    policy=brief(clinical)
    if clinical["reason"]=="confirm_recorded_decision" and clinical["gate"]["proof_complete"] and not claims:
        policy.update(action="accept",reason="confirmation_removed")
    return dict(citation=b4,no_recording=brief(recording),no_target=state,
                no_semantics=semantic,no_escalation=escalation,no_policy=policy)


def assess(row, rec):
    value=replay(row,rec)
    a=value["arms"]
    a.update(interventions(row,rec["output"],a["after"],a["raw"]))
    generated=value["generated"]
    value.update(template=row["template"],tracker=simple_tracker(row["case"]),
                 record_sha256=digest(rec),task=rec["task"],cohort="text" if row["claims"] else "workflow",
                 citation_pass=citation_ok(row["case"],generated["proposal"]) if generated else None)
    return value


def summary(rows):
    result=group_stats(rows)
    for arm in rows[0]["arms"]:
        m=metrics(rows,arm)
        def endorsed(r):
            return r["arms"][arm]["action"]=="accept"
        m["mandatory_review_bypassed"]=rate([r for r in rows if r["reference"]["action"]=="human_review"],endorsed)
        m["decision_or_operation_endorsed"]=rate([r for r in rows if r["operation"] or r["target"] in
                                                 {"resolved","closed"}],endorsed)
        m["route_changed_vs_v6"]=[r["key"] for r in rows if r["arms"][arm]["action"]!=r["arms"]["after"]["action"]]
        m["classes_changed_vs_v6"]=[r["key"] for r in rows if r["arms"][arm]["classes"]!=r["arms"]["after"]["classes"]]
        result["candidates"][arm]=m
    return result


def delta(left,right,measure):
    groups=defaultdict(list)
    for x,y in zip(left,right,strict=True):
        if (x["key"],x["reference"],x["patient"])!=(y["key"],y["reference"],y["patient"]):
            raise ValueError("Unpaired inputs")
        groups[x["patient"]].append(int(measure(x,0))-int(measure(y,1)))
    rng=Random(42)
    clusters=list(groups.values())
    def avg(sample):
        return sum(map(sum,sample))/sum(map(len,sample))
    draws=sorted(avg(rng.choices(clusters,k=len(clusters))) for _ in range(10000))
    return dict(patients=len(groups),n=len(left),effect=avg(clusters),interval=[draws[249],draws[9749]],
                paired_counts=dict(Counter(v for pair in clusters for v in pair)))


def comparisons(arms):
    def route(r,i):
        return r["arms"][("after","raw")[i]]["action"]==r["reference"]["action"]
    def state(r,i):
        return bool(r["generated"] and r["generated"]["proposal"]["target_state"]==r["reference"]["state"])
    comparisons={name+"_route_gain":delta(rows,rows,route) for name,rows in arms.items()}
    if "B2" in arms:
        comparisons["indexed_minus_direct_state"]=delta(arms["B3"],arms["B2"],state)
    if "local" in arms and "B3" in arms:
        comparisons["sonnet_minus_local_state"]=delta(arms["B3"],arms["local"],state)
        comparisons["sonnet_minus_local_route_gain"]=delta(arms["B3"],arms["local"],
            lambda r,i:int(route(r,0))-int(route(r,1)))
    return comparisons


def receipts(tasks):
    n,cost=checked(ROOT,tasks)
    if n!=len(tasks):
        raise ValueError("Incomplete collection. Reconcile first.")
    with (ROOT/"sonnet_spend.jsonl").open() as f:
        book=load(f)
    _,pending,_,attempts=totals(book)
    if pending or len(book)!=2*n or set(attempts.values())!={1}:
        raise ValueError("Ambiguous expenses")
    lines=[]
    for i,(key,args) in enumerate(tasks):
        hold,reply=book[2*i:2*i+2]
        call=load_record(ROOT/"claude"/(key+".json"),key,args)["call"]
        body=read(ROOT/"sonnet_responses"/(key+"-1.json"))
        usage=body["usage"]
        if (hold["task"]!=key or hold["request"]!=reply["request"] or reply["task"]!=key
                or hold["counted_input"]!=call["counted_input_tokens"] or reply["stop"]):
            raise ValueError("Invalid chain")
        lines.append(dict(task=key, model=body["model"],stop=body["stop_reason"],usd=reply["cost"]/SCALE,
            cumulative=reply["cumulative"]/SCALE,maximum=hold["reserve"]/SCALE,
            generation_seconds=reply["seconds"],client_seconds=call["runtime_seconds"],
            input=usage["input_tokens"],output=usage["output_tokens"],
            thinking=usage.get("output_tokens_details",{}).get("thinking_tokens"),
            cache_read=usage.get("cache_read_input_tokens",0),cache_write=usage.get("cache_creation_input_tokens",0)))
    def aggregate(items):
        counts={k:sum(r[k] for r in items) if all(r[k] is not None for r in items) else None
                for k in ("input","output","thinking","cache_read","cache_write","client_seconds","generation_seconds")}
        return dict(counts,attempts=len(items),usd=round(sum(r["usd"] for r in items),7),
                    median_seconds=median(r["client_seconds"] for r in items),
                    terminations=dict(Counter(r["stop"] for r in items)))
    return dict(all=aggregate(lines),by_arm={a:aggregate([r for r in lines if r["task"].endswith(a)])
                                           for a in ("B2","B3")},calls=lines)


def analyze(annotations=None,local_only=False):
    rows,tasks=plan()
    local=[assess(row,r) for row,_,r in records()]
    archive=read(LOCAL/"analysis/metrics.json")
    if [r["record_sha256"] for r in local]!=[r["record_sha256"] for r in archive["rows"]]:
        raise ValueError("Historical records changed")
    result=dict(cohorts={},rows=dict(local=local))
    cohorts={"local":local}
    if not local_only:
        result["spending"]=receipts(tasks)
        for arm in ("B2","B3"):
            values=[]
            for row,(key,args) in zip(rows,[(k,a) for k,a in tasks if k.endswith(arm)],strict=True):
                rec=load_record(ROOT/"claude"/(key+".json"),key,args)
                validate_record(rec,args,"claude")
                values.append(assess(row,rec))
            result["rows"][arm]=values
            cohorts[arm]=values[:24]
            if arm=="B3" and any(u["task"]!=v["task"] for u,v in zip(local,values[:24],strict=True)):
                raise ValueError("Cross-provider task drift")
    def group(part):
        summary_by_arm={}
        for a,items in part.items():
            summary_by_arm[a]=summary(items)
            if a=="local" or annotations is not None:
                audit=read(LOCAL/"explanation_audit.json") if a=="local" else annotations[a]
                summary_by_arm[a]["explanations"]=explain(items,{r["key"]:audit[r["key"]] for r in items if r["generated"]})
        return dict(arms=summary_by_arm,deltas=comparisons(part))
    result["cohorts"]["scheduled"]=group(cohorts)
    if not local_only:
        keep=[i for i in range(24) if all(items[i]["generated"] for items in cohorts.values())]
        result["cohorts"]["matched"]=group({a:[items[i] for i in keep] for a,items in cohorts.items()})
        result["cohorts"]["extension"]=group({a:result["rows"][a][24:] for a in ("B2","B3")})
    return result


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--audit",type=Path)
    p.add_argument("--local-only",action="store_true")
    args=p.parse_args()
    write_new(args.out,analyze(read(args.audit) if args.audit else None,args.local_only))
