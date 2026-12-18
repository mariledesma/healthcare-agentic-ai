"""Explicitly local-only MedGemma development smoke test. One attempt per synthetic input."""
from pathlib import Path
from llm.llm_client import LLMClient, ModelError
from research.phase4_cases import DATA
from research.pilot import generation_inputs
from research.pilot_design import CONFIG, SCHEMA, read, validate_output
from research.provenance import digest
from research.temporal_study import ROSTER
from research.verification_study import write_new

PROMPT = Path("prompts/phase4_state.txt")
FOLDER = Path("results/radiology/phase4/local")


def tasks():
    dataset = read(DATA)
    for row in dataset["scenarios"]:
        if row["key"] in dataset["local_smoke"]:
            _, indexed = generation_inputs(row["case"])
            yield row["key"], (PROMPT.read_text(),dict(indexed,candidate=row["proposal"],roster=ROSTER),
                               "phase4_decision",SCHEMA)


def main():
    client = LLMClient()
    expected = read(CONFIG)["providers"]["local"]
    client.max_tokens = 512
    if (client.model != expected["model"] or client.seed != expected["seed"]
            or client.readiness()["model_digest"] != expected["digest"]):
        raise ValueError("Expected pinned local MedGemma")
    for key,args in tasks():
        path=FOLDER/(key+".json")
        if path.exists():
            if read(path)["task"] != digest(args):
                raise ValueError("Input drift")
            continue
        answer=None
        try:
            out=client.generate_json(*args)
            validate_output(out,SCHEMA)
            answer=out
            status="valid"
        except (ValueError,ModelError) as exc:
            status=type(exc).__name__
        if client.last_call.get("model_digest") != expected["digest"]:
            status,answer="identity_mismatch",None
        write_new(path,dict(key=key,task=digest(args),output=answer,status=status,call=client.last_call))
        print(key,status,flush=True)
        if status=="identity_mismatch":
            break


if __name__=="__main__":
    main()
