"""Portable lock verification and offline preview or explicitly approved commercial collection."""
import argparse
import hashlib
from pathlib import Path

from research.pilot_design import CONFIG, LOCK, read, requests
from research.provenance import digest
from research.run_pilot_c import collect

OUTPUT = Path("results/radiology/pilot_c")


def preflight():
    # Preserve the original manifest, including its one machine-specific prompt path.
    from llm.pilot_transport import LOCK_SHA
    if hashlib.sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA:
        raise ValueError("Unrecognized pilot lock")
    lock = read(LOCK)
    for path, expected in lock["files"].items():
        artifact = Path(path)
        if artifact.is_absolute():
            if artifact.parts[-2:] != ("prompts", "evidence_relations.txt"):
                raise ValueError("Unexpected absolute path in pilot manifest")
            artifact = Path("prompts/evidence_relations.txt")
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Protocol file changed: {artifact}")
    tasks = list(requests())
    if {k: digest(args) for k, args in tasks} != lock["requests"] or len(tasks) != len(lock["requests"]):
        raise ValueError("Request set changed")
    return tasks


def main():
    from llm.pilot_transport import paid_client, preview
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("local", "claude", "gpt"), required=True)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--local-output", type=Path, help="Separate destination for a local replication")
    parser.add_argument("--approve-usd", type=int)
    parser.add_argument("--canary", action="store_true", help="Run only the first locked request and pause")
    args = parser.parse_args()
    cfg, tasks = read(CONFIG), preflight()
    if args.provider == "local":
        from research.run_pilot_c import local_client
        print(len(tasks), "locked tasks", cfg["providers"]["local"])
        if args.run:
            if not args.local_output or args.local_output.resolve() == (OUTPUT/"local").resolve():
                parser.error("Supply a separate --local-output directory for replication")
            collect(local_client(cfg), cfg, "local", args.local_output, tasks)
        return
    print(len(tasks), "locked tasks", cfg["providers"][args.provider], preview(cfg, args.provider, tasks))
    if args.run:
        client = paid_client(cfg, args.provider, tasks, args.approve_usd)
        folder = OUTPUT / args.provider
        if args.canary:
            if folder.exists():
                raise ValueError("Canary requires a fresh output directory")
            # Stop at the task boundary. Never mark a partial session complete.
            class Pause(Exception):
                pass
            def first_only():
                yield tasks[0]
                raise Pause
            try:
                collect(client, cfg, args.provider, folder, first_only())
            except Pause:
                print("Inspect the first task record and usage ledger before resuming.")
        else:
            first = folder / (tasks[0][0]+".json")
            if not first.exists() or read(first)["output"] is None:
                raise ValueError("Run and inspect a successful canary first")
            collect(client, cfg, args.provider, folder, tasks)


if __name__ == "__main__":
    main()
