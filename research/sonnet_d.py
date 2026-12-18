"""Offline by default. One serial, separately authorized Pilot D pass. Never read the old key."""
import argparse
import fcntl
import json
import os
from pathlib import Path
from llm.pilot_transport import PilotClient, _http, preview
from llm.sonnet_budget import RESERVE, SCALE, Stop, charge, load, submit, totals
from research.pilot_d import PROTOCOL, ROOT, collect_one, load_record, preflight, read
from research.provenance import digest

LOCK = "c9951750ab73807cca6c9aae373d8c9e642cce3310276a2833ad81a1cc7e373a"
BOUND = 4_000_000  # 40 cents in ledger units


def locked():
    cfg, tasks = read(PROTOCOL), preflight()
    if digest(cfg) != LOCK or len(tasks) != 20 or len(tasks)*RESERVE > BOUND:
        raise ValueError("Protocol or budget drift")
    return cfg, tasks


def reconcile(root, tasks):
    """Require a contiguous checked prefix, including actual raw receipts. No silent resume."""
    book = root / "sonnet_spend.jsonl"
    entries = []
    if book.exists():
        with book.open() as f:
            entries = load(f)
    spent, pending, _, attempts = totals(entries)
    if pending or spent > BOUND or any(e.get("stop") for e in entries):
        raise ValueError("Outstanding or stopped request")
    replies = [e for e in entries if e["kind"] == "reply"]
    saved = list((root/"claude").glob("*.json"))
    counts = [len(saved), len(attempts), len(list((root/"sonnet_responses").glob("*.json"))),
              len(list((root/"slots").glob("*.usage.json")))]
    if any(n != len(replies) for n in counts) or len(list((root/"slots").glob("*.json"))) != 2*len(replies):
        raise ValueError("Reconcile incomplete commercial collection manually")
    for receipt, (key, args) in zip(replies, tasks[:len(replies)], strict=True):
        record = load_record(root/"claude"/(key+".json"), key, args)
        raw = read(root/"sonnet_responses"/(key+"-1.json"))
        usage = raw["usage"]
        call = record["call"]
        slot = root/"slots"/(receipt["request"]+"-0.json")
        expected = PilotClient(read(PROTOCOL), "claude", [(key, args)], root/"slots", None)
        if (receipt["request"] != digest(expected.request(*args))
                or receipt["task"] != key or receipt["request"] != call["request_sha256"]
                or read(slot)["request_sha256"] != receipt["request"]
                or read(slot.with_suffix(".usage.json")) != {k: usage[k] for k in ("input_tokens","output_tokens")}
                or receipt["response_sha256"] != digest(raw) or receipt["cost"] != charge(usage)
                or receipt["usage"] != usage or raw["model"] != call["model"]
                or any(usage[k] != call[k] for k in ("input_tokens","output_tokens"))):
            raise ValueError("Response accounting mismatch")
        if record["output"] is not None:
            texts = [v["text"] for v in raw["content"] if v["type"] == "text"]
            if texts != [call["raw_response"]] or json.loads(texts[0]) != record["output"]:
                raise ValueError("Parsed output mismatch")
    return len(replies), spent


def stage(root, mode, transport):
    cfg, tasks = locked()
    if mode not in ("canary", "remaining"):
        raise ValueError("Unknown stage")
    client = None

    def send(provider, body, *, count=False):
        if count:
            return transport(provider, body, count=True)
        key = client.task_ids[digest(body)]
        try:
            return submit(body, key, client.last_call["counted_input_tokens"], transport,
                          book=root/"sonnet_spend.jsonl")
        except Stop:
            client.stopped = "Commercial receipt or reservation failed verification"
            raise

    if transport is _http and (root != ROOT or os.getenv("PILOT_D_APPROVAL") != "pilot-d-v1:USD0.40"):
        raise ValueError("Unapproved live transport")
    root.mkdir(parents=True, exist_ok=True)
    with (root/"collection.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        client = PilotClient(cfg, "claude", tasks, root/"slots", send)
        n, spent = reconcile(root, tasks)
        if mode == "canary" and n:
            raise ValueError("Canary already attempted")
        if mode == "remaining" and (not n or read(root/"claude"/"PD01.json")["status"] != "valid"):
            raise ValueError("Valid canary required")
        for key, args in tasks[n:1 if mode == "canary" else len(tasks)]:
            if spent + RESERVE > BOUND:
                raise ValueError("Pilot cap reached")
            collect_one(client, key, args, root/"claude")
            n, spent = reconcile(root, tasks)
            print("Receipts", n, "USD", spent/SCALE)
            if read(root/"claude"/(key+".json"))["status"] != "valid":
                raise ValueError("Inspect invalid generation. Do not retry.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("preview", "canary", "remaining"), default="preview")
    parser.add_argument("--approve-cents", type=int)
    opts = parser.parse_args()
    cfg, tasks = locked()
    print(cfg["providers"]["claude"], preview(cfg, "claude", tasks))
    if opts.stage == "preview":
        return
    if (opts.approve_cents != 40 or os.getenv("PILOT_D_APPROVAL") != "pilot-d-v1:USD0.40"
            or not os.getenv("ANTHROPIC_API_KEY")):
        raise SystemExit("Separate Pilot D approval and process-only credential required")
    if ROOT.resolve() != Path(__file__).resolve().parents[1]/ROOT:
        raise SystemExit("Run from the locked repository root")
    from research.score_d import score, verify_lock
    verify_lock()
    if score("local", read(ROOT/"local_audit.json")) != read(ROOT/"local_metrics.json"):
        raise SystemExit("Local baseline requires reconciliation")
    try:
        stage(ROOT, opts.stage, _http)
    except Exception:
        raise SystemExit("Stopped. Inspect local sanitized records and receipts before resuming.") from None


if __name__ == "__main__":
    main()
