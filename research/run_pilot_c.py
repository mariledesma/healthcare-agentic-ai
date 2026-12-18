"""Run only the locked synthetic comparison. Default behavior is an offline preview."""
import argparse
import hashlib
from pathlib import Path
import platform
import subprocess
from time import perf_counter
from llm.llm_client import LLMClient, ModelError
from research.pilot_design import CONFIG, DATA, LOCK, read, requests, validate_output
from research.provenance import digest
from research.verification_study import write_new


def preflight():
    lock = read(LOCK)
    for path, expected in lock["files"].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Protocol input changed: {path}")
    tasks = list(requests())
    if {k: digest(args) for k, args in tasks} != lock["requests"] or len(tasks) != len(lock["requests"]):
        raise ValueError("Request set changed")
    return tasks


def local_client(cfg):
    client = LLMClient()
    client.max_tokens = cfg["output_limit"]
    ready = client.readiness()
    model = cfg["providers"]["local"]
    if (not ready["ready"] or ready["model_digest"] != model["digest"] or client.model != model["model"]
            or client.seed != model["seed"]):
        raise ValueError("Local model/seed mismatch")
    return client


def collect(client, cfg, name, output, tasks):
    metadata = dict(protocol=digest(read(LOCK)), provider=cfg["providers"][name], python=platform.python_version(),
                    data_sha256=digest(read(DATA)), attempts=cfg["attempts"], output_limit=cfg["output_limit"])
    if not output.exists():
        output.mkdir(parents=True, exist_ok=False)
        write_new(output/"start.json", dict(**metadata, commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip()))
    start = read(output/"start.json")
    if any(start.get(k) != v for k, v in metadata.items()):
        raise ValueError("Incompatible run cache")
    if (output/"complete.json").exists():
        raise ValueError("Completed run is immutable")
    for index, (key, args) in enumerate(tasks, 1):
        path = output / (key + ".json")
        if path.exists():
            saved = read(path)
            checksum = saved.pop("sha256")
            if saved["task_sha256"] != digest(args) or checksum != digest(saved):
                raise ValueError("Changed cached record")
            continue
        record = dict(key=key, task_sha256=digest(args), attempts=[], output=None)
        for attempt in range(cfg["attempts"]):
            started = perf_counter()
            try:
                answer = client.generate_json(*args)
                validate_output(answer, args[-1])
                record["output"] = answer
                status = "valid"
            except ValueError:
                status = "invalid_schema"
            except ModelError:
                status = "failed"
            call = client.last_call
            if name == "local" and call.get("model_digest") != metadata["provider"]["digest"]:
                status = "model_mismatch"
                record["output"] = None
            record["attempts"].append(dict(status=status, call=call, seconds=perf_counter()-started))
            # Never retry a substantive answer or schema failure.
            if status != "failed" or call.get("retryable") is False:
                break
        record["sha256"] = digest(record)
        write_new(path, record)
        print(index, key, status, flush=True)
        if status == "model_mismatch":
            raise ValueError("Model identity changed")
    write_new(output/"complete.json", dict(tasks=len(tasks), protocol=metadata["protocol"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("local", "claude", "gpt"), default="local")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--approve-usd", type=int)
    args = parser.parse_args()
    cfg = read(CONFIG)
    tasks = preflight()
    output = Path("results/radiology/pilot_c") / args.provider
    if not args.run:
        print(len(tasks), "locked requests", cfg["providers"][args.provider])
        if args.provider != "local":
            from llm.pilot_transport import preview
            print(preview(cfg, args.provider, tasks))
        return
    if args.provider == "local":
        client = local_client(cfg)
    else:
        from llm.pilot_transport import paid_client
        client = paid_client(cfg, args.provider, tasks, args.approve_usd)
    collect(client, cfg, args.provider, output, tasks)


if __name__ == "__main__":
    main()
