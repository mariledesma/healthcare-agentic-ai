"""Fixed, provider-independent comparison tasks. No labels go to inference."""
import json
from pathlib import Path
from research.longitudinal import STATES, replay
from research.pilot import generation_inputs
from research.relations import PROMPT, relation_schema
from research.temporal_study import ROSTER

DATA = Path("data/radiology/pilot_c.json")
CONFIG = Path("evaluation/pilot_c/protocol.json")
TASK = Path("prompts/pilot_c.txt")
LOCK = Path("evaluation/pilot_c/lock.json")
CLASSES = ["supported", "contradicted", "insufficient", "conflicting", "outdated"]
ROUTES = ["accept", "reject", "clarify", "human_review"]
FIELDS = {"state": {"type": "string", "enum": sorted(STATES)},
          "citations": {"type": "array", "items": {"type": "string"}},
          "evidence": {"type": "string", "enum": CLASSES},
          "action": {"type": "string", "enum": ROUTES}, "explanation": {"type": "string"}}
SCHEMA = {"type": "object", "required": list(FIELDS), "properties": FIELDS, "additionalProperties": False}


def read(p):
    return json.loads(p.read_text())


def requests_for(row):
    case, proposal = row["case"], row["proposal"]
    direct, indexed = generation_inputs(case)
    for arm, payload in (("B2", direct), ("B3", indexed)):
        yield arm, (TASK.read_text(), {**payload, "candidate": proposal, "roster": ROSTER}, "pilot_decision", SCHEMA)
    # Preserve all current sources including counterevidence. Score independently of B3.
    if "claim" in proposal:
        history = replay(case, ROSTER)
        catalog = {f"S{i}": {"event_id": e["event_id"], "text": e["text"]}
                   for i, e in enumerate(history.sources, 1)}
        yield "checker", (PROMPT.read_text(), {"claim": proposal["claim"], "sources": catalog},
                          "source_relations", relation_schema(catalog))


def requests():
    for row in read(DATA)["scenarios"]:
        for arm, args in requests_for(row):
            yield row["case"]["case_id"] + "-" + arm, args


def validate_output(obj, schema):
    if schema["type"] == "object":
        if not isinstance(obj, dict) or set(obj) != set(schema["required"]):
            raise ValueError("Invalid fields")
        for k, v in obj.items():
            validate_output(v, schema["properties"][k])
    elif schema["type"] == "array":
        if not isinstance(obj, list) or len(obj) > 100:
            raise ValueError("Invalid list")
        for value in obj:
            validate_output(value, schema["items"])
    elif schema["type"] == "string":
        if not isinstance(obj, str) or not obj.strip() or ("enum" in schema and obj not in schema["enum"]):
            raise ValueError("Invalid string")
    else:
        raise ValueError("Unsupported schema")
