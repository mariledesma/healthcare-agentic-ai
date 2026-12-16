"""Prepare an exact four-item synthetic request set. No commercial transport or credentials."""
import argparse
import json
from pathlib import Path
from llm.research_providers import CommercialProvider
from research.pilot import pilot_manifest
from research.provenance import digest
from research.relations import PROMPT, assess
from research.replay_local_holdout import RecordedResponse
from research.verification_study import write_new


def prepare(provider, model):
    plan = pilot_manifest()
    adapter = CommercialProvider(provider, model, token_limit=2048)
    pairs = []
    for item in plan["items"]:
        patient = item["patient"]
        local = json.loads(Path(f"results/radiology/relations_dev_v1/{patient}.json").read_text())
        saved = local.pop("sha256")
        if digest(local) != saved:
            raise ValueError("Local artifact changed")
        replay = RecordedResponse(local["result"]["call"])
        source = list(item["input"]["sources"].values())
        result = assess(item["input"]["claim"], source, replay)
        request = adapter.request(PROMPT.read_text(), item["input"], "source_relations", item["schema"])
        pairs.append(dict(patient=patient, local_record=saved, local_class=result["classification"],
                          input_sha256=digest(item["input"]), request_sha256=digest(request),
                          schema_sha256=digest(item["schema"]), prompt_sha256=plan["prompt_sha256"]))
    return dict(provider=provider, model=model, paid_enabled=False, outbound_requests=0,
                scope="Proposed synthetic source interpretation pilot, development only", pairs=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("anthropic", "openai"), required=True)
    parser.add_argument("--model", required=True, help="Exact model identifier for an offline request preview")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_new(args.output, prepare(args.provider, args.model))
