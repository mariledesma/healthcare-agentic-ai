"""Conservative, single-finding checks over the current report and linked exam chain."""
from collections import defaultdict
from decimal import Decimal
import re

from research.contradictions import UNCERTAIN

FINDING = re.compile(r"\b(?:nodules?|lesions?|mass(?:es)?|opacit(?:y|ies)|findings?)\b")
COUNTS = {"solitary": 1, "single": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
TREND = {
    "increase": r"increas(?:e|ed|ing)|grew|grown|larger|enlarging",
    "decrease": r"decreas(?:e|ed|ing)|smaller|shrank|shrinking",
    "stable": r"stable|unchanged|no (?:interval )?change",
}
AMBIGUOUS = re.compile(
    r"\b(?:previously|prior|formerly|history|historical|from|versus|compared|approximately|"
    r"about|at least|up to|bilateral|another|other|either|without change|no (?:interval )?"
    r"(?:increase|decrease|growth)|not (?:increased|decreased|stable|unchanged))\b")


def attributes(text):
    """Extract limited attributes. Multiple values are ambiguous, never arbitrarily resolved."""
    result = defaultdict(set)
    for part in re.split(r"(?<!\d)\.|\.(?!\d)|[;!?\n]|\b(?:but|however|whereas)\b", text.lower()):
        for amount, unit in re.findall(r"\b(\d+(?:\.\d+)?)\s*(mm|cm)\b", part):
            result["size_mm"].add(Decimal(amount) * (10 if unit == "cm" else 1))
        result["side"].update(re.findall(r"\b(left|right)\b", part))
        for direction, pattern in TREND.items():
            if re.search(r"\b(?:" + pattern + r")\b", part):
                result["trend"].add(direction)
        if not FINDING.search(part):
            continue
        for count in re.findall(r"\b(solitary|single|one|two|three|four|five|\d+)\b"
                                r"(?=(?:\s+[a-z]+){0,3}\s+(?:lesions?|nodules?|masses|mass)\b)", part):
            # A number with a unit describes a dimension, not a lesion count.
            if count.isdigit() and re.search(r"\b" + count + r"\s*(?:mm|cm)\b", part):
                continue
            result["count"].add(int(count) if count.isdigit() else COUNTS[count])
        if re.search(r"\bsolitary\b", part):
            result["count"].add(1)
        if re.search(r"\b(?:absent|not (?:seen|present|visualized|identified)|(?:no|without) (?:evidence of )?(?:[a-z]+ ){0,4}(?:nodules?|lesions?|masses|mass|opacit(?:ies|y)))\b", part):
            if not re.search(r"\b(?:no (?:interval )?change|without change)\b", part):
                result["presence"].add("absent")
        elif re.search(r"\b(?:present|seen|identified|visualized|measures?|demonstrated)\b", part):
            result["presence"].add("present")
    return {key: values for key, values in result.items() if values}


def report_conflicts(claim, report):
    source, assertion = report["text"], claim["text"]
    documented, claimed = attributes(source), attributes(assertion)
    if not claimed and not FINDING.search(assertion.lower()):
        return []
    evidence = [{"event_id": report["event_id"], "field": "text", "quote": source}]
    flags = []
    ambiguous = any(AMBIGUOUS.search(t.lower()) or UNCERTAIN.search(t) for t in (source, assertion))
    for field in sorted(documented.keys() | claimed.keys()):
        values = documented.get(field, set())
        asserted = claimed.get(field)
        if not values:
            reason, verdict = "missing_report_attribute", "insufficient"
        elif len(values) > 1:
            reason, verdict = "conflicting_report_attributes", "insufficient"
        elif not asserted:
            continue
        elif values == asserted:
            if not (UNCERTAIN.search(source) and not UNCERTAIN.search(assertion)):
                continue
            reason, verdict = "ambiguous_attribute_comparison", "insufficient"
        elif ambiguous or len(asserted) > 1 or report.get("assertion_status", "confirmed") != "confirmed":
            reason, verdict = "ambiguous_attribute_comparison", "insufficient"
        else:
            reason, verdict = "contradicted_report_attribute", "contradicted"
        flags.append(dict(claim_id=claim["claim_id"], concept=field, reason=reason,
                          verdict=verdict, evidence=evidence))
    # An internally inconsistent report cannot establish one definitive interpretation.
    if any(f["reason"] == "conflicting_report_attributes" for f in flags):
        return [f for f in flags if f["reason"] == "conflicting_report_attributes"]
    if claimed and report["event_id"] not in claim["evidence_ids"]:
        flags.append(dict(claim_id=claim["claim_id"], concept="report", reason="missing_report_citation",
                          verdict="insufficient", evidence=evidence))
    return flags


STEPS = re.compile(r"\b(scheduled|performed|completed|complete|done|reviewed|closed|resolved|"
                   r"review (?:is|was|has been) completed?|signed off)\b", re.I)
NONASSERTION = re.compile(
    r"\b(?:not|never|no|without|pending|awaiting|before|until|if|to be|will be|should be|"
    r"must be|may be|cannot confirm|yet to be|plan to|to complete)\b", re.I)


def asserted_steps(text):
    """Return affirmative workflow assertions including additional clauses in a rationale."""
    steps = set()
    for clause in re.split(r"[.,;!?\n]|\b(?:but|and|however|although)\b", text.lower()):
        for match in STEPS.finditer(clause):
            word = match.group()
            prefix = clause[:match.start()]
            if NONASSERTION.search(prefix + word) or re.match(r"\s+for\s+review", clause[match.end():]):
                continue
            if word in ("closed", "resolved") or (
                    word in ("complete", "completed", "done") and
                    re.search(r"\b(?:case|follow[- ]?up|loop|workup)\b", prefix) and
                    not re.search(r"\b(?:exam(?:ination)?|scan|study|imaging)\b", prefix)):
                steps.add("closed")
            elif word in ("complete", "completed", "done"):
                steps.add("performed")
            elif word.startswith("review") or word == "signed off":
                steps.add("reviewed")
            else:
                steps.add(word)
    return steps


def evidence_conflicts(claims, events, observation):
    flags = []
    report = next((e for e in events if e["event_id"] == observation["current_report_id"]), None)
    chain = [e for e in events if e["event_id"] in observation["evidence_ids"]]
    for claim in claims:
        if report:
            flags.extend(report_conflicts(claim, report))
        for step in sorted(asserted_steps(claim["text"])):
            if any(e["kind"] == step and e["event_id"] in claim["evidence_ids"] for e in chain):
                continue
            flags.append({
                "claim_id": claim["claim_id"], "concept": step, "verdict": "insufficient",
                "reason": "closure_requires_approval" if step == "closed" else "unverified_workflow_step",
                "observed_state": observation["state"],
                "evidence": [{"event_id": e["event_id"], "field": "kind", "quote": e["kind"]}
                             for e in chain],
            })
    return flags
