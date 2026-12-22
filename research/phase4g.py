"""Post-hoc dependency checks over a frozen 4f proof. Never promote a withheld action."""
from research.phase4f_proof import decision as frozen, ROLES
from research.radiology import timestamp


def decision(task, extracted):
    verdict = frozen(task, extracted)
    if verdict["label"] != "supported":
        return verdict
    index = {s["id"]:s for s in task["sources"]}
    ledger = []
    for a in extracted:
        s = index[a["id"]]
        if (a["finding"] == task["finding"] == s["body"].partition(":")[0].strip()
                and all(s[k] == task[k] for k in ("cycle","exam"))):
            ledger.append(dict(s,kind=a["kind"],sign=a["assertion"],at=timestamp(s["occurred"])))
    version = max(e["version"] for e in ledger if e["kind"]=="DOCUMENTED" and e["sign"]=="yes")
    active = [e for e in ledger if e["version"]==version]
    proof = [e for e in active if e["id"] in verdict["witness"]]

    def dispute(reason, records):
        ids = sorted(set(verdict["witness"]) | {e["id"] for e in records})
        return dict(label="conflicting",action="human_review",reason=reason,witness=ids,executed=False)

    for e in proof:
        if e["kind"] in {"PERFORMED","ACKNOWLEDGED"}:
            opposed = [r for r in active if r["kind"]=="RECOMMENDED" and r["sign"]=="no"
                       and r["at"] <= e["at"]]
            if opposed:
                return dispute("disputed_advice",opposed)
        if e["kind"]=="ASSIGNED" and (task["target"]!="ASSIGNED" or e["at"]==max(r["at"] for r in proof)):
            peers = [r for r in active if r["kind"]=="ASSIGNED" and r["sign"]=="yes"
                     and r["at"]==e["at"] and task["roster"].get(r["actor"]) in ROLES]
            if len({r["actor"] for r in peers})>1:
                return dispute("ambiguous_owner",peers)
        if e["kind"] in {"REVIEWED","RESOLVED","ALTERNATIVE","CLOSED"} or (
                e["kind"]=="PERFORMED" and "external" in e):
            owner = max(r["at"] for r in proof if r["kind"]=="ASSIGNED"
                        and r["actor"]==e["actor"] and r["at"]<e["at"])
            opposed = [r for r in active if r["kind"]=="ASSIGNED" and r["sign"]=="no"
                       and r["actor"]==e["actor"] and owner<=r["at"]<=e["at"]]
            if opposed:
                return dispute("disputed_owner",opposed)
    return verdict


def replay():
    from research.phase4f_score import read, ROOT, LOCK
    probes = read(ROOT/"stress.json")["rows"]
    for r in probes:
        assert frozen(r["task"],r["events"]) == r["observed"]
        v = decision(r["task"],r["events"])
        print(r["pair"],r["side"],v["reason"],(v["label"]=="supported")==(r["expected"]=="supported"))
    rows = read(ROOT/"analysis/metrics.json")["rows"]
    for arm in ("B1","B3"):
        changed = []
        for case,r in zip(read(LOCK)["rows"],rows,strict=True):
            assert case["key"]==r["key"]
            events = r["extractions"][arm]
            old = frozen(case["task"],events)
            if old != decision(case["task"],events):
                changed.append(r["key"])
        print(arm,len(rows),"changed",changed)


if __name__=="__main__":
    replay()
