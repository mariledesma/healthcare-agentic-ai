"""Technical ramp over the existing synthetic tasks. No outcome-based selection."""
from pathlib import Path
from llm.pilot_transport import paid_client, reconcile
from llm.sonnet_budget import summary, RESERVE, SCALE
from research.pilot_design import read, CONFIG, validate_output
from research.portable_pilot import preflight
from research.provenance import digest
from research.run_pilot_c import collect

PLAN = Path("evaluation/pilot_c/sonnet_plan.json")


def initial(tasks):
    ids = read(PLAN)["first_five"]
    return [(key,args) for key,args in tasks if key.split("-")[0] in ids]


def verify_five(folder):
    tasks = preflight()
    subset = initial(tasks)
    if {p.stem for p in folder.glob("*.json")} != {"start", *(k for k,_ in subset)}:
        raise ValueError("Unexpected collection state")
    records = {}
    for key,args in subset:
        record = read(folder/(key+".json"))
        checksum = record.pop("sha256")
        call = record["attempts"][-1]["call"]
        if (checksum != digest(record) or record["task_sha256"] != digest(args) or record["key"] != key
                or call["returned_model"] != read(CONFIG)["providers"]["claude"]["model"]
                or record["attempts"][-1]["status"] != "valid"):
            raise ValueError("Review pilot responses before expansion")
        validate_output(record["output"],args[-1])
        records[key] = record
    ledger = reconcile(folder.parent/"claude_ledger",records)
    budget = summary(folder.parent/"sonnet_spend.jsonl")
    if (ledger["requires_reconciliation"] or budget["attempts"] != len(subset) or budget["pending"]
            or budget["remaining_pilot_usd"] < (len(tasks)-len(subset))*2*RESERVE/SCALE):
        raise ValueError("Reconcile billing or insufficient retry headroom")
    return dict(verified=len(records),budget=budget)


def collect_stage(folder, five):
    tasks, cfg = preflight(),read(CONFIG)
    client = paid_client(cfg,"claude",tasks,2)
    if not five:
        collect(client,cfg,"claude",folder,tasks)
        return

    class Pause(Exception):
        pass

    def first_five():
        yield from initial(tasks)
        raise Pause

    try:
        collect(client,cfg,"claude",folder,first_five())
    except Pause:
        print(verify_five(folder))
