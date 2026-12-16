"""Replay the archived local checkpoint without contacting a model or altering results."""
import argparse
import json
from pathlib import Path

from research.local_holdout import digest, preflight, read
from research.score_local_holdout import evaluate
from run_prototype import run_pipeline


class RecordedResponse:
    def __init__(self, call):
        self.last_call = call
        self.used = False

    def generate_json(self, prompt, payload, name, schema):
        call = self.last_call
        if self.used or not call or call["status"] != "completed":
            raise ValueError("Missing or failed recorded call")
        if (call["input_sha256"] != digest(payload) or call["schema_sha256"] != digest(schema)
                or call["system_prompt_sha256"] != digest(prompt) or call["schema_name"] != name):
            raise ValueError("Recorded model inputs changed")
        self.used = True
        return json.loads(call["raw_response"])


def replay(directory):
    _, data = preflight()
    for i, scenario in enumerate(data["scenarios"]):
        path = directory / f"case_{i:02d}.json"
        saved = read(path)
        client = RecordedResponse(saved["semantic_verification"].get("model_call"))
        replayed = run_pipeline(scenario["case"], scenario["proposal"], semantic=True, client=client)
        if client.used != bool(client.last_call) or saved != replayed:
            raise ValueError(f"Replay mismatch in {path}")
    if read(directory / "metrics.json") != evaluate(directory):
        raise ValueError("Metrics differ from replay")
    return len(data["scenarios"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    print(f"Reproduced {replay(args.run)} decisions and the saved metrics offline.")
