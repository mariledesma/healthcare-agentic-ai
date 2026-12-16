"""Source-level interpretation separated from evidence aggregation and policy."""
import copy
import re
from pathlib import Path
from llm.llm_client import ModelError

PROMPT = Path(__file__).resolve().parents[1] / "prompts/evidence_relations.txt"
RELATIONS = ("supports", "opposes", "unknown", "mixed")
# Conservative fallback for a model treating documentation gaps as negative observations.
GAP = re.compile(r"\b(?:not (?:yet )?(?:documented|recorded|available|provided|reported|included|assessed)|"
                 r"unavailable|undocumented|unconfirmed|unknown|cannot be assessed|"
                 r"no (?:record|documentation|information|data) (?:of|on|about)|"
                 r"no [\w -]{0,45}(?:result|record|report|note|documentation)s? (?:is |are )?(?:available|included|provided))\b", re.I)


def relation_schema(keys):
    relation = {"type": "object", "additionalProperties": False,
                "required": ["explanation", "relation"],
                "properties": {"explanation": {"type": "string"},
                               "relation": {"type": "string", "enum": list(RELATIONS)}}}
    return {"type": "object", "additionalProperties": False, "required": list(keys),
            "properties": {key: relation for key in keys}}


def aggregate(rows):
    values = {r["relation"] for r in rows}
    if "mixed" in values or {"supports", "opposes"} <= values:
        return "conflicting"
    if "opposes" in values:
        return "contradicted"
    if "supports" in values:
        return "supported"
    return "insufficient"


def assess(claim, sources, client):
    """Evaluate all eligible sources, including any counterevidence omitted by the proposal."""
    result = dict(classification="insufficient", evidence=[], call=None, status="no_evidence")
    if not sources:
        return result
    if not isinstance(claim, str) or not claim.strip() or len(claim) > 4000 or len(sources) > 16:
        raise ValueError("Invalid claim or source budget")
    catalog = {f"S{i}": {"event_id": e["event_id"], "text": e["text"]}
               for i, e in enumerate(sources, 1)}
    try:
        answer = client.generate_json(PROMPT.read_text(), {"claim": claim, "sources": catalog},
                                      "source_relations", relation_schema(catalog))
        if not isinstance(answer, dict) or set(answer) != set(catalog):
            raise ValueError("Incomplete source coverage")
        rows = []
        for key, source in catalog.items():
            item = answer[key]
            if (not isinstance(item, dict) or set(item) != {"relation", "explanation"}
                    or item["relation"] not in RELATIONS or not isinstance(item["explanation"], str)
                    or not item["explanation"].strip()):
                raise ValueError("Malformed relation")
            raw = item["relation"]
            # A gap alone is not evidence of the opposite. Abstain on ambiguous passages.
            veto = raw != "unknown" and GAP.search(source["text"]) is not None
            # The model explanation is retained separately from the published justification.
            rows.append(dict(**source, raw_relation=raw, relation="unknown" if veto else raw,
                             explanation=item["explanation"], gap_veto=veto,
                             justification=("The source reports a documentation gap. Its scope needs clarification."
                                            if veto else item["explanation"])))
        result.update(status="completed", evidence=rows, classification=aggregate(rows))
    except (ValueError, ModelError, KeyError, TypeError) as exc:
        result.update(status="failed", error=type(exc).__name__)
    finally:
        result["call"] = copy.deepcopy(client.last_call)
    return result
