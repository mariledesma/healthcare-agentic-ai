"""Development pilot. Simulated suggestions only. No actuation or commercial transport."""
import argparse
import json
from pathlib import Path
from llm.llm_client import ModelError
from llm.research_providers import Provider, local_provider
from research.longitudinal import STATES, govern, replay, validate_record
from research.provenance import digest
from research.radiology import timestamp
from research.relations import relation_schema, PROMPT
from research.temporal_study import ROSTER, development
from research.verification_study import write_new

PROPOSAL = {"type": "object", "additionalProperties": False,
            "required": ["target_state", "evidence_ids", "finding_id"],
            "properties": {"target_state": {"type": "string", "enum": sorted(STATES)},
                           "evidence_ids": {"type": "array", "items": {"type": "string"}},
                           "finding_id": {"type": "string"}}}
TASK = ("Report the current evidenced state for this synthetic finding at the cutoff. "
        "Cite every required event by ID. Acknowledgment, review, resolution and explicit "
        "signed closure are distinct. Use only the supplied evidence. Do not execute an action.")


def read_events(case):
    cutoff = validate_record(case)
    return [e for e in case["events"] if e["finding_id"] == case["finding_id"]
            and max(timestamp(e["occurred_at"]), timestamp(e["recorded_at"])) <= cutoff]


def generation_inputs(case):
    events = read_events(case)
    base = dict(finding_id=case["finding_id"], as_of=case["as_of"], events=events)
    # A bounded read-only controller indexes reports and exam events, without a state verdict.
    index = {}
    for event in events:
        index.setdefault(event.get("report_id", event["event_id"]), []).append(event["event_id"])
    exams = sorted({e["exam_id"] for e in events if e.get("exam_id")})
    return base, {**base, "report_index": index, "exam_ids": exams}


def suggest(client: Provider, payload):
    try:
        p = client.generate_json(TASK, payload, "workflow_proposal", PROPOSAL)
        if (not isinstance(p, dict) or set(p) != set(PROPOSAL["required"])
                or not isinstance(p["target_state"], str) or p["target_state"] not in STATES
                or not isinstance(p["finding_id"], str) or not isinstance(p["evidence_ids"], list)
                or not all(isinstance(i, str) for i in p["evidence_ids"])):
            raise ModelError("Invalid proposal")
        return dict(proposal=p, call=client.last_call, status="completed")
    except ModelError:
        return dict(proposal=None, call=client.last_call, status="failed")


def compare(case, client: Provider):
    direct, indexed = generation_inputs(case)
    history = replay(case, ROSTER)
    b1 = dict(target_state=history.state, evidence_ids=history.chain, finding_id=case["finding_id"])
    b2, b3 = suggest(client, direct), suggest(client, indexed)
    p = b3["proposal"]
    b4 = full = None
    if p:
        # Standard citation checks do not infer event order, authorization or current version.
        ids = {e["event_id"] for e in direct["events"]}
        valid = (p["finding_id"] == case["finding_id"] and bool(p["evidence_ids"])
                 and set(p["evidence_ids"]).issubset(ids))
        b4 = dict(action="accept" if valid else "reject", proposal_sha256=digest(p))
        full = govern(case, p, ROSTER)
    return dict(case=case, B1=b1, B2=b2, B3=b3, B4=b4, proposed=full, execution_performed=False)


def pilot_manifest():
    """Same four synthetic items for local and commercial providers, no model calls."""
    data = json.loads(Path("data/radiology/relations_dev.json").read_text())
    items = []
    seen = set()
    for patient, label, claim, texts in data:
        if label in seen:
            continue
        seen.add(label)
        catalog = {f"S{i+1}": {"event_id": f"e{i}", "text": t} for i, t in enumerate(texts)}
        items.append(dict(patient=patient, input=dict(claim=claim, sources=catalog),
                          schema=relation_schema(catalog)))
    return dict(scope="Synthetic disclosed pilot, one example per reference class. No paid calls.",
                prompt_sha256=digest(PROMPT.read_text()), items=items, paid_enabled=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local", action="store_true", help="Also run two local state-generation arms")
    args = parser.parse_args()
    pilot = pilot_manifest()
    if args.local:
        client = local_provider()
        if not client.readiness()["ready"] or client.model != "medgemma1.5:4b":
            raise ValueError("Local MedGemma is required")
        pilot["local_smoke"] = [compare(row["case"], client) for row in development()
                                if row["template"] in ("late_scan_import", "missing_ack")]
    write_new(args.output, pilot)
