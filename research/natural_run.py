"""Serial, resumable synthetic development collector and offline replay."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from research.natural import histories, episode
from research.short_agent import MODEL, request, write_new, submit, summary, RESERVE, SCALE, _http

ROOT = Path("results/radiology/natural")
BOOK = ROOT / "sonnet_spend.jsonl"


def budget():
    prior = [summary(p) for p in ROOT.parent.glob("*/sonnet_spend.jsonl") if p != BOOK]
    current = summary(BOOK) if BOOK.exists() else {}
    if (any(p["pending"] for p in prior) or current.get("pending") or
            abs(sum(p["accounted_usd"] for p in prior) - 1.379694) > 1e-7 or
            current.get("accounted_usd", 0) + RESERVE / SCALE > .47 or
            current.get("attempts", 0) >= 48):
        raise RuntimeError("Expense or run limit")


def generate(body, local, step):
    if local:
        return request("generate", body)
    budget()
    count = _http("anthropic", {k:v for k,v in body.items() if k != "max_tokens"}, count=True)
    return submit(body, step, count["input_tokens"], _http, BOOK)


def collect(provider, replay=True):
    if provider not in ("local", "sonnet", "compact"):
        raise ValueError("Unknown provider")
    folder = ROOT / provider
    if not replay:
        folder.mkdir(parents=True, exist_ok=True)
    local = provider != "sonnet"
    cache = {}

    def store(path, data):
        if path.exists():
            if json.loads(path.read_text()) != data:
                raise RuntimeError("Drift: " + path.name)
        elif replay:
            raise RuntimeError("Missing: " + path.name)
        else:
            write_new(path, data)

    def ask(stage, prompt, data, schema):
        step = task["patient"] + "-" + stage
        if provider == "compact" and "explanation" in schema["properties"]:
            schema = json.loads(json.dumps(schema))
            del schema["properties"]["explanation"]
            schema["required"].remove("explanation")
            prompt += " Output action, label and cited document IDs only. No prose."
        content = json.dumps(data, sort_keys=True)
        if local:
            body = dict(model=MODEL, system=prompt, prompt=content, format=schema,
                        options=dict(seed=42, temperature=0, num_ctx=8192, num_predict=512), stream=False)
        else:
            body = dict(model="claude-sonnet-5-5", system=prompt, max_tokens=512,
                        messages=[dict(role="user", content=content)], thinking=dict(type="between_tools"),
                        output_config=dict(effort="low", format=dict(type="json_schema", schema=schema)))
        store(folder / (step+".input.json"), body)
        signature = json.dumps(body, sort_keys=True)
        if signature in cache:
            store(folder / (step+".reuse.json"), dict(source=cache[signature]))
        else:
            cache[signature] = step
        path = folder / (cache[signature]+".reply.json")
        if provider == "compact" and stage == "select":
            origin = ROOT / "local"
            if json.loads((origin / (step+".input.json")).read_text()) != body:
                raise RuntimeError("Selection drift")
            store(folder / (step+".reuse.json"), dict(source="../local/"+step))
            path = origin / path.name
        if not path.exists() and not replay:
            start = time.monotonic()
            raw = generate(body, local, step)
            write_new(path, dict(raw=raw, seconds=time.monotonic()-start))
        reply = json.loads(path.read_text())["raw"]
        if reply.get("done_reason" if local else "stop_reason") != ("stop" if local else "end_turn"):
            raise ValueError("truncated")
        result = json.loads(reply["response"] if local else reply["content"][-1]["text"])
        if not isinstance(result, dict) or set(result) != set(schema["properties"]):
            raise ValueError("schema")
        for key, spec in schema["properties"].items():
            value = result[key]
            if spec["type"] == "array":
                if not isinstance(value, list) or any(not isinstance(v, str) or
                        v not in spec["items"].get("enum", [v]) for v in value):
                    raise ValueError("array")
            elif not isinstance(value, str) or value not in spec.get("enum", [value]):
                raise ValueError("string")
        return result

    for task in histories():
        try:
            row = episode(task, ask)
        except ValueError as exc:
            row = dict(error=str(exc))
        store(folder / (task["patient"]+".json"), row)
        if not replay:
            print(task["patient"], flush=True)
        yield task, row


if __name__ == "__main__":
    provider, = sys.argv[1:]
    if provider == "sonnet":
        budget()
        os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
        secret = subprocess.run(["/usr/bin/security","find-generic-password","-a",os.environ["USER"],
                                 "-s","radiology-pilot-c","-w"], capture_output=True, timeout=180, check=True)
        os.environ["ANTHROPIC_API_KEY"] = secret.stdout.strip().decode()
    list(collect(provider, replay=False))
