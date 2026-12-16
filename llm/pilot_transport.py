"""Restricted HTTP transport for the locked synthetic pilot. No automatic SDK retries."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from llm.llm_client import ModelError
from llm.research_providers import CommercialProvider
from research.pilot_design import CONFIG, LOCK, read
from research.provenance import digest
from research.verification_study import write_new

LOCK_SHA = "879c1b68db65328256f2507807a8ed5a750e1721bda405c34deade05fad63e78"
ENDPOINTS = {"anthropic": "https://api.anthropic.com/v1/messages",
             "openai": "https://api.openai.com/v1/responses"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _http(provider, payload, *, count=False):
    if provider == "anthropic":
        headers = {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}
    else:
        headers = {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]}
    url = ENDPOINTS[provider] + ("/count_tokens" if count else "")
    request = Request(url, data=json.dumps(payload).encode(),
                      headers={**headers, "Content-Type": "application/json"})
    with build_opener(NoRedirect(), ProxyHandler({})).open(request, timeout=120) as response:
        return json.loads(response.read(2_000_000))


def preview(cfg, name, tasks):
    model = cfg["providers"][name]
    if not model.get("enabled", True):
        return {"status": "disabled", "model": model["model"]}
    per = cfg["input_reserve"] * model["input_per_million"] + cfg["output_limit"] * model["output_per_million"]
    return {"attempts": len(tasks)*cfg["attempts"], "per_attempt_usd": per/1e6,
            "one_pass_reserve_usd": per*len(tasks)/1e6,
            "retry_inclusive_reserve_usd": per*len(tasks)*cfg["attempts"]/1e6}


class BudgetStop(RuntimeError):
    """Stop the entire run instead of turning a configuration fault into a model judgment."""


class PilotClient(CommercialProvider):
    def __init__(self, cfg, name, tasks, ledger, sender):
        model = cfg["providers"][name]
        self.cfg, self.settings = cfg, model
        self.sender, self.ledger = sender, ledger
        self.attempts = cfg["attempts"]
        super().__init__(model["provider"], model["model"], transport=self._submit,
                         limit=len(tasks)*self.attempts, token_limit=cfg["output_limit"],
                         rates_per_million=(model["input_per_million"], model["output_per_million"]))
        self.quota = Counter(digest(self.request(*args)) for _, args in tasks)
        self.allowed = frozenset(self.quota)
        self.task_ids = {digest(self.request(*args)):task for task,args in tasks}

    def request(self, prompt, data, name, schema):
        request = super().request(prompt, data, name, schema)
        if self.provider == "anthropic":
            request["thinking"] = {"type": self.settings["thinking"]}
            request["output_config"]["effort"] = self.settings["effort"]
        return request

    def _submit(self, request):
        key = digest(request)
        self.ledger.mkdir(parents=True, exist_ok=True)
        # Reserve a durable slot BEFORE any network activity. A crash still consumes it.
        for i in range(self.quota[key] * self.attempts):
            path = self.ledger / f"{key}-{i}.json"
            try:
                write_new(path, {"request_sha256": key, "attempt": i+1})
                break
            except FileExistsError:
                continue
        else:
            self.stopped = "Persistent request limit exhausted"
            raise BudgetStop(self.stopped)
        try:
            if self.provider == "anthropic":
                body = {k: v for k, v in request.items() if k != "max_tokens"}
                count = self.sender(self.provider, body, count=True)["input_tokens"]
                if type(count) is not int or not 0 < count <= self.cfg["input_reserve"] - 1000:
                    self.stopped = "Input count exceeds the approved envelope"
                    raise BudgetStop(self.stopped)
                self.last_call["counted_input_tokens"] = count
            if self.sender is _http:
                from llm.sonnet_budget import submit, Stop
                try:
                    reply = submit(request, self.task_ids[key], count, _http)
                except Stop as exc:
                    self.stopped = str(exc)
                    raise BudgetStop(self.stopped) from None
                except (HTTPError, TimeoutError, ConnectionError):
                    raise
                except Exception:
                    self.stopped = "Unexpected transport or persistent ledger error"
                    raise BudgetStop(self.stopped) from None
            else:
                reply = self.sender(self.provider, request)
        except HTTPError as exc:
            self.last_call["http_status"] = exc.code
            self.retryable = exc.code in (408, 429, 500, 502, 503, 504, 529)
            if not self.retryable:
                self.stopped = "Commercial API configuration or authorization failed"
            raise
        except (TimeoutError, ConnectionError):
            self.retryable = True
            raise
        except BudgetStop:
            raise
        except Exception:
            if self.sender is _http:
                self.stopped = "Request preflight or transport failed"
            raise
        usage = reply.get("usage", {})
        self.last_call["returned_model"] = reply.get("model")
        if reply.get("model") != self.model:
            self.stopped = "Provider returned a different model"
            raise BudgetStop(self.stopped)
        for field, ceiling in (("input_tokens", self.cfg["input_reserve"]),
                               ("output_tokens", self.cfg["output_limit"])):
            if type(usage.get(field)) is not int or not 0 <= usage[field] <= ceiling:
                self.stopped = "Usage outside the approved envelope"
                raise BudgetStop(self.stopped)
        write_new(path.with_suffix(".usage.json"), {k: usage[k] for k in ("input_tokens", "output_tokens")})
        return reply

    def generate_json(self, *args):
        self.retryable, self.stopped = False, None
        try:
            return super().generate_json(*args)
        except ModelError:
            if self.stopped:
                # The collector stops before saving a task for a configuration
                # fault. Keep a sanitized durable trace alongside its budget slot.
                from uuid import uuid4
                write_new(self.ledger / f"stop-{uuid4().hex}.json", {
                    "cause": self.stopped, "request_sha256": self.last_call["request_sha256"],
                    "http_status": self.last_call.get("http_status"),
                    "returned_model": self.last_call.get("returned_model")})
                raise BudgetStop(self.stopped) from None
            raise
        finally:
            if self.sender is _http and self.task_ids.get(self.last_call["request_sha256"]) == "PC01-B2":
                self.retryable = False
            self.last_call.update(retryable=self.retryable, options=self.settings,
                                  max_output_tokens=self.token_limit)


def paid_client(cfg, name, tasks, approval):
    if name != "claude" or not cfg["providers"][name].get("enabled", True):
        raise BudgetStop("This study has no approved live configuration for that provider")
    if approval != 2 or os.environ.get("PILOT_C_APPROVAL") != "pilot-c-v1:claude:USD2":
        raise BudgetStop("Explicit pilot and budget approval required")
    if hashlib.sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA or cfg != read(CONFIG):
        raise BudgetStop("Unexpected comparison protocol")
    from research.pilot_integrity import verify_analysis
    from research.portable_pilot import preflight
    verify_analysis()
    if tasks != preflight() or not os.environ.get("ANTHROPIC_API_KEY"):
        raise BudgetStop("Unapproved inputs or missing credential")
    if preview(cfg, name, tasks)["retry_inclusive_reserve_usd"] > min(approval, cfg["max_usd"]):
        raise BudgetStop("Budget exceeded")
    from llm.sonnet_budget import ROOT, BOOK
    if ROOT.resolve() != Path("results/radiology/pilot_c").resolve():
        raise BudgetStop("Run from the locked checkout root")
    if not BOOK.exists() and ((ROOT/"sonnet_responses").exists() or any((ROOT/"claude_ledger").glob("*.usage.json"))):
        raise BudgetStop("Missing persistent spending record")
    client = PilotClient(cfg, name, tasks, ROOT/"claude_ledger", _http)
    return client


def reconcile(ledger, records):
    """Count reserved attempts even when a crash left no response or task record."""
    from collections import defaultdict
    ledger = Path(ledger)
    slots, costs = Counter(), defaultdict(list)
    stop_count = 0
    for path in ledger.glob("*.json"):
        if path.name.startswith("stop-"):
            stop_count += 1
            continue
        if path.name.endswith(".usage.json"):
            if not path.with_name(path.name.replace(".usage.json", ".json")).exists():
                raise ValueError("Orphan provider usage record")
            continue
        slot = read(path)
        key = slot["request_sha256"]
        if path.name != f"{key}-{slot['attempt']-1}.json":
            raise ValueError("Invalid commercial reservation identity")
        slots[key] += 1
        usage = path.with_suffix(".usage.json")
        if usage.exists():
            value = read(usage)
            costs[key].append((value["input_tokens"], value["output_tokens"]))
    calls = [a["call"] for record in records.values() for a in record["attempts"]]
    expected = Counter(c["request_sha256"] for c in calls)
    actual = Counter((key, i, o) for key, values in costs.items() for i,o in values)
    reported = Counter((c["request_sha256"], c["input_tokens"], c["output_tokens"])
                       for c in calls if c.get("input_tokens") is not None)
    if expected - slots or reported - actual:
        raise ValueError("Commercial ledger omits recorded attempts or usage")
    return dict(reserved=slots.total(), responses_with_usage=actual.total(),
                additional_reservations=(slots-expected).total(), missing_usage=slots.total()-actual.total(),
                additional_usage=(actual-reported).total(), configuration_stops=stop_count,
                requires_reconciliation=bool(slots != expected or actual != reported or
                                             slots.total() != actual.total() or stop_count))
