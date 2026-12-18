"""Single serial ledger for the repository's Anthropic pilot. Units are tenths of a microdollar."""
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError

from research.provenance import digest

ROOT = Path(__file__).resolve().parents[1] / "results/radiology/pilot_c"
BOOK = ROOT / "sonnet_spend.jsonl"
SCALE = 10_000_000
CAP = 2 * SCALE
RESERVE = 7000 * 20 + 512 * 100
TRANSIENT = {408, 429, 500, 502, 503, 504, 529}


class Stop(RuntimeError):
    """Deliberately sanitized. Never log authentication or server error bodies."""


def charge(usage):
    def tokens(obj, key, default=None):
        n = obj.get(key, default)
        if type(n) is not int or n < 0:
            raise Stop("Invalid token counts")
        return n
    # Provider output_tokens includes any thinking. Cache fields are separate.
    base = tokens(usage,"input_tokens") * 20 + tokens(usage,"output_tokens") * 100
    writes = tokens(usage,"cache_creation_input_tokens",0)
    cache = usage.get("cache_creation") or {}
    short = tokens(cache,"ephemeral_5m_input_tokens",0)
    long = tokens(cache,"ephemeral_1h_input_tokens",0)
    if short + long > writes:
        raise Stop("Unexpected cache accounting")
    return base + tokens(usage,"cache_read_input_tokens",0) + short*25 + (writes-short)*40


def append(stream, entry):
    row = dict(entry, utc=datetime.now(timezone.utc).isoformat())
    stream.write(json.dumps(dict(row, checksum=digest(row)),allow_nan=False)+"\n")
    stream.flush()
    os.fsync(stream.fileno())


def totals(rows):
    pending, completed, spent, attempted = {}, set(), 0, {}
    for row in rows:
        key = row["request"]
        if row["kind"] == "reserve":
            if key in completed or key in pending or row["reserve"] != RESERVE:
                raise Stop("Invalid or duplicate reservation")
            pending[key] = RESERVE
            attempted[key] = attempted.get(key,0)+1
        elif row["kind"] in ("reply","error"):
            if key not in pending:
                raise Stop("Orphaned expense")
            pending.pop(key)
            spent += row["cost"]
            if row["kind"] == "reply" or not row.get("retryable"):
                completed.add(key)
        else:
            raise Stop("Unrecognized spending entry")
        if spent+sum(pending.values()) != row["cumulative"]:
            raise Stop("Spending chain mismatch")
    return spent, pending, completed, attempted


def load(stream):
    stream.seek(0)
    rows = []
    for line in stream:
        row = json.loads(line)
        if row.pop("checksum") != digest(row):
            raise Stop("Corrupt spending record")
        rows.append(row)
    return rows


def summary(path=BOOK):
    with path.open() as stream:
        rows = load(stream)
    spent,pending,_,attempts = totals(rows)
    return dict(attempts=sum(attempts.values()), replies=sum(r["kind"]=="reply" for r in rows),
                pending=len(pending), accounted_usd=(spent+sum(pending.values()))/SCALE,
                limits_usd=CAP/SCALE,remaining_pilot_usd=(CAP-spent-sum(pending.values()))/SCALE)


def submit(request, task, counted, send, book=BOOK):
    """Hold a process lock through the HTTP call. Uncertain failures consume the full reserve."""
    key = digest(request)
    if (not 0 < counted <= 6000 or request["model"] != "claude-sonnet-5-5" or
            request["max_tokens"] != 512 or "cache_control" in request or "tools" in request):
        raise Stop("Outside approved envelope")
    with book.open("a+") as stream:
        fcntl.flock(stream,fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = load(stream)
        spent, pending, completed, attempts = totals(rows)
        if pending or spent + RESERVE > CAP or key in completed or attempts.get(key,0) >= 2:
            raise Stop("Budget, outstanding reservation or duplicate request")
        if any(r.get("stop") for r in rows):
            raise Stop("Resolve prior transport fault before continuing")
        meta = dict(request=key, task=task, model=request["model"], attempt=attempts.get(key,0)+1)
        append(stream,dict(meta,kind="reserve",counted_input=counted,reserve=RESERVE,cumulative=spent+RESERVE))
        start = perf_counter()
        try:
            reply = send("anthropic",request)
        except Exception as exc:
            status = exc.code if isinstance(exc,HTTPError) else None
            transient = status in TRANSIENT or isinstance(exc,(TimeoutError, ConnectionError))
            append(stream,dict(meta,kind="error",cost=RESERVE,cumulative=spent+RESERVE,
                               seconds=perf_counter()-start,http_status=status,error=type(exc).__name__,
                               retryable=transient,stop=not transient or meta["attempt"]>=2))
            raise
        usage = reply["usage"]
        cost = charge(usage)
        stop = (cost > RESERVE or usage["input_tokens"] > 7000 or usage["output_tokens"] > 512 or
                reply["model"] != request["model"] or usage.get("cache_creation_input_tokens") or
                usage.get("cache_read_input_tokens") or usage.get("service_tier") not in (None,"standard"))
        append(stream,dict(meta,kind="reply",usage=usage,cost=cost,cumulative=spent+cost,
                           seconds=perf_counter()-start,stop=bool(stop),response_sha256=digest(reply)))
        # Preserve raw API response, including incomplete or malformed text, before parsing.
        raw = book.parent / "sonnet_responses"
        raw.mkdir(exist_ok=True)
        with (raw / (task+"-"+str(meta["attempt"])+".json")).open("x") as out:
            json.dump(reply,out,indent=2,allow_nan=False)
        if stop:
            raise Stop("Unexpected model, cache, tier or expense")
        return reply
