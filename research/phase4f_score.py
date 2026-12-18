"""Offline analysis. No provider calls. All fractions store numerator and denominator."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from random import Random
from statistics import median

from llm.sonnet_budget import load, SCALE
from research.phase4e_analysis import delta
from research.phase4e_review import review as prior_review
from research.phase4e_design import ROOT as OLD
from research.phase4d_score import ROOT as LOCAL
from research.phase4f_collect import locked, verify, ROOT, LOCK, read, digest, load_record
from research.phase4f_proof import decision, lexical, snapshot, KINDS, REMOVALS
from research.verification_study import write_new


def frac(items,fn):
    return [sum(bool(fn(x)) for x in items),len(items)]


def four(items):
    """(key, correct route or None, valid explanation or None, unsupported, withheld)."""
    scored=[x for x in items if x[1] is not None and x[2] is not None]
    counts={k:[] for k in ("correct_valid","correct_invalid","incorrect_valid","incorrect_invalid")}
    for key,d,j,*_ in scored:
        counts[("correct" if d else "incorrect")+("_valid" if j else "_invalid")].append(key)
    hidden=len(counts["correct_invalid"])
    correct=sum(x[1] for x in scored)
    return dict(ids=counts,counts={k:len(v) for k,v in counts.items()},
                hidden_per_correct=[hidden,correct],hidden_per_evaluable=[hidden,len(scored)],
                observed_hidden_per_scheduled=[hidden,len(items)],
                hidden_per_all_correct_routes=[hidden,sum(x[1] is True for x in items)],
                missing_decision=[x[0] for x in items if x[1] is None],
                missing_justification=[x[0] for x in items if x[1] is not None and x[2] is None],
                valid_justification=frac(scored,lambda x:x[2]),
                invalid_among_withheld_unsupported=frac([x for x in scored if x[3] and x[4]],lambda x:not x[2]))


def historical():
    prior_review()
    report=read(OLD/"comparison.json")
    out={}
    for arm,rows in report["rows"].items():
        notes=read(LOCAL/"explanation_audit.json") if arm=="local" else read(OLD/"judgments.json")[arm]
        for cohort,group in (("core",rows[:24]),("extension",rows[24:])):
            if not group:
                continue
            data=[]
            for r in group:
                ref=r["reference"]
                raw=r["arms"]["raw"]["action"]
                audit=notes.get(r["key"],{})
                if audit and audit["answer_sha256"]!=r["arms"]["after"]["answer_sha256"]:
                    raise ValueError("Historical judgment drift")
                data.append((r["key"],raw==ref["action"] if raw else None,audit.get("grounded"),
                             set(ref["classes"])!={"supported"},raw!="accept"))
            out[arm+"_"+cohort]=four(data)
    return out


def prf(tp,predicted,expected):
    return dict(precision=[tp,predicted],recall=[tp,expected],
                f1=2*tp/(predicted+expected) if predicted+expected else None)


def extraction(rows,arm):
    gold,pred=Counter(),Counter()
    for r in rows:
        for counter,events in ((gold,r["reference"]["events"]),(pred,r["extractions"][arm])):
            counter.update((r["key"],d["id"],d["kind"],d["finding"],d["assertion"]) for d in events)
    def scores(index):
        def sub(c):
            return Counter({k:v for k,v in c.items() if index is None or k[2]==index})
        a,b=sub(gold),sub(pred)
        return prf((a&b).total(),b.total(),a.total())
    def matched(length):
        def short(items):
            c=Counter()
            for k,v in items.items():
                c[k[:length]]+=v
            return c
        return (short(gold)&short(pred)).total()
    return dict(exact=scores(None),per_event={k:scores(k) for k in KINDS},
                correct_kind=[matched(3),gold.total()],association_given_kind=[matched(4),matched(3)],
                linked_kind_recall=[matched(4),gold.total()])


def assess(row,records):
    task=row["task"]
    visible={s["id"] for s in task["sources"]}
    raw={arm:rec["output"] for arm,rec in records.items()}
    extracted=(raw["B3"] or {}).get("events",[])
    rules=lexical(task)
    arms={name:ans or {} for name,ans in raw.items()}
    arms["B1"]=decision(task,rules)
    trace=None
    if raw["B3"]:
        proposed=raw["B3"]
        ids=set(proposed["citations"])
        arms["B4"]=dict(proposed)
        if proposed["action"]=="accept" and (not ids or not ids<=visible):
            arms["B4"].update(action="clarify")
        mentions=[e for e in extracted if e["kind"]==task["target"] and e["assertion"]=="yes"]
        arms["taxonomy"]=dict(action="accept" if mentions else "reject",
                              label="supported" if mentions else "insufficient")
        trace=snapshot(task,extracted)
        arms["full"]=trace["verdict"]
        for removal in REMOVALS:
            arms["no_"+removal]=decision(task,extracted,removal)
        arms["veto"]=arms["full"] if proposed["action"]=="accept" else proposed
    else:
        for a in ["B4","taxonomy","full","veto"]+["no_"+x for x in REMOVALS]:
            arms[a]={}
    return dict(key=row["key"],patient=row["patient"],family=row["family"],reference=row["reference"],
                target=task["target"],visible=sorted(visible),arms=arms,trace=trace,
                extractions=dict(B1=rules,B3=extracted),records={a:digest(r) for a,r in records.items()})


def outcomes(rows,arm):
    def action(r):
        return r["arms"][arm].get("action")
    def valid(r):
        return r["reference"]["action"]==action(r)
    def accepted(r):
        return action(r)=="accept"
    bad=[r for r in rows if r["reference"]["label"]!="supported"]
    transfers=[r for r in bad if r["target"] in {"ASSIGNED","ORDERED","REVIEWED","SCHEDULED","PERFORMED","CLOSED"}]
    eligible=[r for r in rows if r["reference"]["action"]=="accept"]
    review=[r for r in rows if action(r)=="human_review"]
    required=[r for r in rows if r["reference"]["action"]=="human_review"]
    nonreview=[r for r in rows if r not in required]
    tp=sum(map(valid,review))
    pairs=list(zip(rows[::2],rows[1::2],strict=True))
    stats={}
    for axis in ("action","label"):
        changes=[p for p in pairs if p[0]["reference"][axis]!=p[1]["reference"][axis]]
        constant=[p for p in pairs if p not in changes]
        def both(p):
            return all(r["arms"][arm].get(axis)==r["reference"][axis] for r in p)
        stats[axis]=dict(sensitivity=frac(changes,both),correct_invariance=frac(constant,both),
            unchanged=frac(constant,lambda p:bool(p[0]["arms"][arm].get(axis)) and
                           p[0]["arms"][arm].get(axis)==p[1]["arms"][arm].get(axis)))
    return dict(route=frac(rows,valid),evidence=frac(rows,lambda r:r["arms"][arm].get("label")==r["reference"]["label"]),
        unsupported_accepted=frac(bad,accepted),unsupported_withheld=frac(bad,lambda r:action(r) and not accepted(r)),
        valid_rejected=frac(eligible,lambda r:action(r)=="reject"),valid_retained=frac(eligible,accepted),
        invalid_transition=frac(transfers,accepted),premature_closure=frac([r for r in transfers if r["target"]=="CLOSED"],accepted),
        required_review_bypass=frac(required,accepted),escalation=prf(tp,len(review),len(required)),
        unnecessary_escalation=frac(nonreview,lambda r:action(r)=="human_review"),burden=[len(review),len(rows)],
        wrong=[r["key"] for r in rows if not valid(r)],pairs=stats,
        changed_from_full=[r["key"] for r in rows if action(r)!=r["arms"]["full"].get("action")])


def justification(rows,arm,audit):
    data=[]
    complete=[]
    for r in rows:
        a=r["arms"][arm]
        ref=r["reference"]
        key=r["key"]+"-"+arm
        item=audit.get(key)
        if item and (item["hash"]!=digest(a) or not item["reason"] or
                     (item["valid"] is not None and type(item["valid"]) is not bool)):
            raise ValueError("Unbound audit")
        if a:
            complete.append(r)
        data.append((r["key"],a["action"]==ref["action"] if a else None,item["valid"] if item else None,
                     ref["label"]!="supported",a.get("action")!="accept"))
    def cites(r):
        return set(r["arms"][arm]["citations"])
    ids=[(r,c) for r in complete for c in cites(r)]
    return dict(matrix=four(data),real_cited_ids=frac(ids,lambda p:p[1] in p[0]["visible"]),
                listed_witness_precision=frac(ids,lambda p:p[1] in p[0]["reference"]["witness"]),
                sufficient_citations=frac(complete,lambda r:set(r["reference"]["witness"])<=cites(r)<=set(r["visible"])),
                wrong_class_when_withheld=frac([r for r in complete if r["reference"]["label"]!="supported"
                    and r["arms"][arm]["action"]!="accept"],lambda r:r["arms"][arm]["label"]!=r["reference"]["label"]))


def analyze(audit):
    roster=locked()
    n,cost=verify(ROOT,roster)
    if n!=len(roster):
        raise ValueError("Incomplete collection")
    with (ROOT/"sonnet_spend.jsonl").open() as f:
        ledger=load(f)
    rows,receipts,packet=[],[],[]
    for i,row in enumerate(read(LOCK)["rows"]):
        records={}
        for j in (2*i,2*i+1):
            key,args=roster[j]
            arm=key[-2:]
            rec=load_record(ROOT/"claude"/(key+".json"),key,args)
            receipt=ledger[2*j+1]
            usage=receipt["usage"]
            records[arm]=rec
            receipts.append(dict(key=key,status=rec["status"],client=rec["call"]["runtime_seconds"],
                seconds=receipt["seconds"],input=usage["input_tokens"],output=usage["output_tokens"],
                cache_read=usage["cache_read_input_tokens"],cache_write=usage["cache_creation_input_tokens"],
                thinking=usage["output_tokens_details"]["thinking_tokens"],usd=receipt["cost"]/SCALE))
            if rec["output"]:
                answer={k:v for k,v in rec["output"].items() if k!="events"}
                packet.append((key,dict(task=row["task"],answer=answer)))
        rows.append(assess(row,records))
    if set(audit)!={k for k,_ in packet}:
        raise ValueError("Missing or extra judgments")
    Random(167).shuffle(packet)
    def compare(a,b):
        return delta(rows,rows,lambda r,i:r["arms"][(a,b)[i]].get("action")==r["reference"]["action"])
    overall={k:sum(a[k] for a in receipts) for k in ("client","seconds","input","output","thinking","cache_read","cache_write")}
    overall.update(attempts=n,usd=cost/SCALE,median=median(a["client"] for a in receipts),
                   failures=[a["key"] for a in receipts if a["status"]!="valid"])
    return dict(summary=overall,calls=receipts,rows=rows,metrics={a:outcomes(rows,a) for a in rows[0]["arms"]},
        extraction={a:extraction(rows,a) for a in ("B1","B3")},
        interpretation={a:justification(rows,a,audit) for a in ("B2","B3")},
        effects={a+"_minus_"+b:compare(a,b) for a,b in
                 [("full","B3"),("full","B2"),("B3","B2"),("full","taxonomy"),("full","B1")]},
        historical=historical()),packet


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--audit",type=Path,required=True)
    opt=p.parse_args()
    report,packet=analyze(read(opt.audit))
    opt.out.mkdir(parents=True,exist_ok=False)
    write_new(opt.out/"metrics.json",report)
    write_new(opt.out/"masked.json",{f"item-{i:03}":r for i,(_,r) in enumerate(packet)})
    write_new(opt.out/"linkage.json",{f"item-{i:03}":k for i,(k,_) in enumerate(packet)})
