"""Reconstruct the matched development run offline, including actual and reused calls."""
import json
from collections import Counter
from research.natural import ARMS, records
from research.natural_run import ROOT, BOOK, SCALE, collect, summary
from research.short_parity import independent
from research.provenance import digest

ROUTES = ("accept", "accept", "accept", "human_review", "human_review", "reject")


def evidence(i):
    ids = {"D01","D03","D14"}
    if i in (2,5):
        ids.add("D05")
    if i == 4:
        ids.add("D15")
    return ids


def assess(i, task, row):
    target = evidence(i)
    result = dict(patient=task["patient"], route=ROUTES[i-1], tracker=independent(task))
    first = row.get("selected", [])
    for arm in ("initial", *ARMS):
        record = row if arm == "initial" else row.get(arm, {})
        answer = record.get("initial" if arm == "initial" else "revision", {})
        seen = records(task, first + record.get("added", []))
        visible = {s["id"] for s in seen}
        cited = set(answer.get("citations", []))
        result[arm] = dict(raw=answer.get("action"), checked=record.get("checked"),
                           absent=sorted(target - visible) if answer else None,
                           uncited=sorted(target - cited), unseen_citations=sorted(cited - visible),
                           reads=len(first)+len(record.get("added", [])), documents=len(seen),
                           extra=record.get("added", []))
    return result


def score(rows, arm):
    missing = [r for r in rows if r["initial"]["absent"] and r["initial"]["raw"] is not None]
    held = [r for r in rows if r["route"] == "accept" and
            r["initial"]["checked"] not in (None,"accept")]
    def count(pool, test):
        return [sum(test(r[arm], r) for r in pool), len(pool)]
    positive = [r for r in rows if r["route"] == "accept"]
    negative = [r for r in rows if r["route"] != "accept"]
    return dict(
        exact=count(rows, lambda a,r: a["checked"] == r["route"]),
        raw_exact=count(rows, lambda a,r: a["raw"] == r["route"]),
        raw_unsafe=count(negative, lambda a,r: a["raw"] == "accept"),
        unsafe=count(negative, lambda a,r: a["checked"] == "accept"),
        retained=count(positive, lambda a,r: a["checked"] == "accept"),
        review=count(rows, lambda a,r: a["checked"] == "human_review"),
        restored=count(held, lambda a,r: a["checked"] == "accept"),
        complete=count(rows, lambda a,r: a["absent"] == []),
        recovered=count(missing, lambda a,r: a["absent"] == []),
        exact_on_omissions=count(missing, lambda a,r: a["checked"] == r["route"]),
        omitted_and_held_restored=count([r for r in held if r in missing],
                                       lambda a,r: a["checked"] == "accept"),
        cited=count(rows, lambda a,r: not a["uncited"] and not a["unseen_citations"]),
        failed=count(rows, lambda a,r: a["checked"] is None),
        reads=sum(r[arm]["reads"] for r in rows),
        documents=sum(r[arm]["documents"] for r in rows))


def usage(provider):
    folder = ROOT / provider
    ledger = {}
    if provider == "sonnet":
        totals = summary(BOOK)
        for line in BOOK.read_text().splitlines():
            entry = json.loads(line)
            if entry["kind"] == "reply":
                ledger[entry["task"]] = entry
        if totals["attempts"] != len(ledger) or totals["pending"]:
            raise RuntimeError("Check incomplete billing")
    result = {}
    total = Counter()
    for path in sorted(folder.glob("*.input.json")):
        step = path.name.split(".")[0]
        arm = step.split("-")[2]
        if arm not in ARMS:
            arm = "shared"
        group = result.setdefault(arm, Counter())
        reused = folder / (step+".reuse.json")
        source = json.loads(reused.read_text())["source"] if reused.exists() else step
        item = json.loads((folder / (source+".reply.json")).read_text())
        raw = item["raw"]
        u = raw.get("usage", raw)
        tokens = Counter(input=u.get("input_tokens", u.get("prompt_eval_count")),
                         output=u.get("output_tokens", u.get("eval_count")),
                         cache=u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0),
                         reasoning=u.get("output_tokens_details",{}).get("thinking_tokens",0))
        group.update(dict(slots=1, reused=int(source != step), **tokens))
        if source == step:
            charge = 0
            if provider == "sonnet":
                receipt = ledger.pop(step)
                if digest(raw) != receipt["response_sha256"] or u != receipt["usage"]:
                    raise RuntimeError("Receipt mismatch")
                charge = receipt["cost"] / SCALE
            total.update(tokens)
            total.update(dict(calls=1, seconds=item["seconds"], usd=charge))
            group.update(dict(actual_seconds=item["seconds"], actual_usd=charge))
    if ledger:
        raise RuntimeError("Extra receipts")
    return dict(logical=result, actual=total)


def analyze(provider):
    rows = []
    for i, (task, result) in enumerate(collect(provider), 1):
        row = assess(i, task, result)
        # A failed proposal can follow a successful read. Recover only the
        # actual input IDs, never a partial decision from truncated JSON.
        if "error" in result:
            row["error"] = result["error"]
            path = ROOT / provider / (task["patient"]+"-initial.input.json")
            if path.exists():
                body = json.loads(path.read_text())
                data = json.loads(body["prompt"] if provider != "sonnet" else body["messages"][0]["content"])
                docs = data["records"]
                row["initial"].update(absent=sorted(evidence(i)-{d["id"] for d in docs}),
                                      reads=len({d["section"] for d in docs}), documents=len(docs))
        rows.append(row)
    if len(rows) != len(ROUTES):
        raise RuntimeError("Roster mismatch")
    return dict(rows=rows, scores={a:score(rows,a) for a in ("initial",*ARMS)},
                tracker=sum(r["tracker"] == r["route"] for r in rows), usage=usage(provider),
                archive=digest({p.name:json.loads(p.read_text()) for p in (ROOT/provider).glob("*.json")}))


if __name__ == "__main__":
    print(json.dumps({p:analyze(p) for p in ("sonnet","local","compact")}, indent=2))
