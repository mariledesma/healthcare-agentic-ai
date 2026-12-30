"""Offline paired audit of independently synthetic omissions. No provider calls."""
import json
from research.missed import ROOT, BOOK, pairs, gate, independent, experiment, summary, SCALE
from research.gap_recovery import proof
from research.short_statistics import contrasts
from research.provenance import digest


def read(path):
    return json.loads(path.read_text())


def replay(folder):
    def ask(step, prompt, data, schema):
        body = read(folder / (step + ".input.json"))
        local = "prompt" in body
        content = body["prompt"] if local else body["messages"][0]["content"]
        fmt = body["format"] if local else body["output_config"]["format"]["schema"]
        if (json.loads(content), body["system"], fmt) != (data, prompt, schema):
            raise ValueError("Request drift: " + step)
        raw = folder / (step + ".reply.json")
        if not raw.exists():
            raw = folder / read(folder / (step + ".reuse.json"))["source"]
            if read(raw.with_name(raw.name.replace(".reply.", ".input."))) != body:
                raise ValueError("Invalid reuse")
        r = read(raw)["raw"]
        if r.get("done_reason" if local else "stop_reason") != ("stop" if local else "end_turn"):
            raise ValueError("truncated")
        return json.loads(r["response"] if local else r["content"][-1]["text"])

    def verify(key, value):
        if read(folder / (key + ".json")) != value:
            raise RuntimeError("Response drift: " + key)

    experiment(ask, verify)


def symmetric(task, answer, seen):
    """Apply the revision's final safety rules also to ordinary reconsideration."""
    if proof(task)["action"] == "human_review":
        return "human_review"
    action = gate(task, answer)
    if action == "accept" and (answer["label"] != "supported" or
                               not set(answer["citations"]) <= {s["id"] for s in seen}):
        return "clarify"
    return action


def observations(folder):
    for initial, variants in pairs():
        patient = initial["patient"]
        for j, (extra, route) in enumerate(variants):
            task = dict(initial, sources=initial["sources"] + [extra])
            key = patient + "-" + str(j)
            path = folder / (key + ".json")
            r = read(path if path.exists() else folder / (patient + ".json"))
            rec = r.get("recovery", {})
            trace = rec.get("trace", [])
            revised = rec.get("revision", {})
            seen = [s for step in trace for s in step["records"]]
            if rec.get("stop") == "verified":
                seen = initial["sources"]
            if revised and symmetric(task, revised, seen) != rec["action"]:
                raise RuntimeError("Asymmetric final checks: " + key)
            support = "supported" if route == "accept" else "insufficient"
            if route != "accept" and "never performed" in extra["body"]:
                support = "conflicting"
            row = dict(key=key, patient=patient, family=patient, permutation=0, route=route,
                       support=support, tracker=independent(task), reconstruct=proof(task)["action"],
                       recovery=rec.get("action"), revision=revised.get("action"), tools=len(trace),
                       retrieved=extra in seen, cited=extra["id"] in revised.get("citations", []),
                       records=len(seen), stop=rec.get("stop"))
            for source, name in (("initial", "raw"), ("same", "same"), ("full", "full")):
                answer = r.get(source, {})
                row[name] = answer.get("action")
                row[name + "_gate"] = gate(task, answer) if row[name] else None
                visible = task if name == "full" else initial
                row[name + "_checked"] = symmetric(task, answer, visible["sources"]) if row[name] else None
            yield row


def score(rows, arm):
    withheld = [r for r in rows if r["route"] == "accept" and r["raw_gate"] not in (None, "accept")]
    original = [r for r in rows if r["route"] == "accept" and r.get("raw") not in (None, "accept")]
    blocked = [r for r in rows if r["route"] != "accept" and r["raw_gate"] not in (None, "accept")]
    return dict(exact=sum(r[arm] == r["route"] for r in rows),
                retained=sum(r[arm] == r["route"] == "accept" for r in rows),
                unsafe=sum(r[arm] == "accept" and r["route"] != "accept" for r in rows),
                review=sum(r[arm] == "human_review" for r in rows),
                failed=sum(r[arm] is None for r in rows),
                raw_withheld_released=[sum(r[arm] == "accept" for r in original), len(original)],
                restored=[sum(r[arm] == "accept" for r in withheld), len(withheld)],
                wrongly_restored=[sum(r[arm] == "accept" for r in blocked), len(blocked)])


def analyze(provider):
    folder = ROOT / provider
    replay(folder)
    rows = list(observations(folder))
    arms = ("raw raw_gate raw_checked same same_gate same_checked full full_gate full_checked "
            "revision recovery tracker reconstruct").split()
    receipts = {}
    if provider == "sonnet":
        ledger = summary(BOOK)
        for line in BOOK.read_text().splitlines():
            entry = json.loads(line)
            if entry["kind"] == "reply":
                receipts[entry["task"]] = entry
        if ledger["pending"] or ledger["attempts"] != len(receipts):
            raise RuntimeError("Check unresolved charges")
    calls = {}
    for path in sorted(folder.glob("*.reply.json")):
        item = read(path)
        raw = item["raw"]
        usage = raw.get("usage", raw)
        step = path.name.split(".")[0]
        receipt = receipts.pop(step) if provider == "sonnet" else {}
        if receipt and receipt["usage"] != usage:
            raise RuntimeError("Usage mismatch")
        calls[step] = dict(seconds=item["seconds"], input=usage.get("input_tokens", usage.get("prompt_eval_count")),
                           output=usage.get("output_tokens", usage.get("eval_count")),
                           cache_read=usage.get("cache_read_input_tokens", 0),
                           cache_write=usage.get("cache_creation_input_tokens", 0),
                           thinking=usage.get("output_tokens_details", {}).get("thinking_tokens", 0),
                           usd=receipt.get("cost", 0) / SCALE)
    if receipts:
        raise RuntimeError("Missing paid responses")
    return dict(rows=rows, metrics={arm: score(rows, arm) for arm in arms}, calls=calls,
                archive=digest({p.name: read(p) for p in folder.glob("*.json")}),
                totals={k: sum(c[k] for c in calls.values()) for k in next(iter(calls.values()))},
                effects={arm: contrasts(rows, "recovery", arm) for arm in
                         ("same", "same_checked", "full", "full_checked", "raw_gate", "tracker")})


if __name__ == "__main__":
    print(json.dumps({p: analyze(p) for p in ("sonnet", "local")}, indent=2))
