"""Bounded, finding-scoped interpretation of cited and uncited source spans.

Only explicit values in the supported vocabulary can establish an observation.
A model's support label is necessary but never sufficient for automatic release.
"""
import re
from collections import defaultdict
from decimal import Decimal
from research.claim_checks import COUNTS, asserted_steps, attributes
from research.contradictions import UNCERTAIN
from research.phase4b import gap
from research.pilot_design import CLASSES

OBJECTS = re.compile(r"\b(cyst|nodule|lesion|mass|opacity|finding|focus)\b")
COUNT = re.compile(
    r"\b(solitary|single|one|two|three|four|five|\d+)\s+"
    r"(?:(?:rounded|round|incidental|left|right|renal|hepatic|adrenal|pulmonary|splenic)\s+){0,4}"
    + OBJECTS.pattern)
PLANES = re.compile(r"\b(axial|sagittal|coronal|oblique)\b")
ORGANS = {"renal":"kidney", "kidney":"kidney", "adrenal":"adrenal", "hepatic":"liver",
          "liver":"liver", "lung":"lung", "pulmonary":"lung", "splenic":"spleen", "spleen":"spleen"}
HISTORY = re.compile(r"\b(previously|previous|prior|historical|formerly|history of|used to|versus)\b")
APPROX = re.compile(r"\b(approximately|about|at least|less than|up to|between|larger than|smaller than)\b|[<>≈]")
MISSING = re.compile(r"\b(unspecified|not assessed|unknown|unrecorded|unavailable|not stated|not documented|not specified)\b")
UNSAFE = re.compile(r"\b(or|either|bilateral|another|different|multiple|possibly|if|planned|requested|recommended|pending|will|should|would|could|may|unable|unclear)\b")
# Words outside this grammar can qualify an otherwise true proposition (e.g. "benign").
# Retain such text for review instead of accepting a partial lexical match.
VOCAB = set("""
a an the its it this that there is are was were has have been only one two three four five
single solitary incidental right left sided rounded round in of on and seen present identified
visualized described measures measure measuring diameter size mm cm stable unchanged increased
decreased enlarged larger smaller contrast intravenous iv with without used administered
obtained acquired images image views series no not absent
""".split()) | set(ORGANS)


def split_spans(text):
    return [s.strip() for s in re.split(r"(?<!\d)\.|\.(?!\d)|[;!?\n]|\b(?:but|whereas|however)\b|"
                                       r",\s*(?=(?:no|without|prior|comparison|size|side|location|contrast)\b)|"
                                       r"\band\s+(?=(?:no|prior|comparison|size|side|location)\b)",
                                       text, flags=re.I) if s.strip()]


def extract(span, *, claim=False):
    """Each key is a separate fact. Do not make a whole sentence negative for one gap."""
    text = span.lower()
    findings = set(OBJECTS.findall(text))
    facts = defaultdict(set)
    uncertain = set()
    missing = gap(text) or MISSING.search(text)
    uncertain_span = bool(UNSAFE.search(text) or UNCERTAIN.search(text) or HISTORY.search(text))
    # Explicit point comparisons are unsafe for ranges and multiple dimensions.
    if re.search(r"\d\s*(?:[-–×x]|to)\s*\d", text):
        uncertain_span = True
    words = set(re.findall(r"[a-z]+", text))

    def add(key, value, ambiguous=False):
        if ambiguous or uncertain_span or missing:
            uncertain.add(key)
        else:
            facts[key].add(str(value))

    attrs = attributes(text)
    # Use the same vocabulary for counts and named subjects. In particular,
    # never interpret the digits of a decimal measurement as a lesion count.
    for count in COUNT.finditer(text):
        if count.start() and text[count.start()-1] in ".-":
            continue
        word = count.group(1)
        attrs.setdefault("count",set()).add(COUNTS.get(word,word))
    if claim and re.search(r"\d", text) and not ({"size_mm","count"} & attrs.keys()):
        uncertain.add("unparsed_number")
    if claim and re.search(r"\b(?:one|two|three|four|five|single|solitary)\b",text) and not findings:
        uncertain.add("unbound_count")
    if claim and "enlarged" in words:
        uncertain.add("unparsed_modifier")
    for field in ("side","size_mm","count","trend"):
        for value in attrs.get(field, ()):
            if isinstance(value, Decimal):
                value = format(value.normalize(), "f")
            add(field, value, bool((field == "size_mm" and APPROX.search(text)) or
                                   re.search(r"\b(?:no|not|without)\b", text)))
    for word in sorted(words.intersection(ORGANS)):
        add("organ", ORGANS[word], bool(re.search(r"\b(?:no|not|without)\b", text)))
    if words & {"round", "rounded"}:
        add("shape", "round", bool(re.search(r"\b(?:no|not)\b", text)))
    for obj in sorted(findings):
        neg = re.search(rf"\bno (?:\w+ ){{0,3}}{obj}\b|\b{obj} (?:is )?(?:absent|not (?:present|seen|identified))\b", text)
        affirmative = re.search(r"\b(present|seen|identified|visualized|described|confirms?|measures?|measuring|solitary|single)\b",text)
        if re.search(r"\bno (?:interval )?(?:change|growth|comparison|increase|decrease)\b", text):
            uncertain.add("presence:"+obj)
        elif not neg and re.search(r"\b(?:no|not|without|absent|negative for|denies)\b", text):
            uncertain.add("presence:"+obj)
        elif neg or affirmative:
            add("presence:"+obj, "absent" if neg else "present")
    if "incidental" in words:
        add("context", "incidental", bool(re.search(r"\b(?:no|not)\b", text)))
    if "contrast" in words:
        neg = re.search(r"\b(?:without|no) (?:iv |intravenous )?contrast|contrast (?:was |is )?not (?:used|administered)", text)
        pos = re.search(r"\bwith (?:iv |intravenous )?contrast|contrast (?:was |is )?(?:used|administered)", text)
        dual = neg and pos and len(re.findall(r"\bcontrast\b", text)) > 1
        if dual or (not neg and re.search(r"\b(?:not|no|without|never)\b",text)):
            uncertain.add("contrast")
        elif neg or pos:
            add("contrast", "absent" if neg else "present")
            if "iv" in words or "intravenous" in words:
                add("contrast_route", "iv")
        else:
            uncertain.add("contrast")
    for plane in PLANES.findall(text):
        if re.search(r"\b(acquired|obtained|performed)\b", text):
            neg = re.search(r"\bnot (?:acquired|obtained|performed)|\bno "+plane+r"\b", text)
            ambiguous = not neg and re.search(r"\b(?:not|never|no|without)\b", text)
            # Acquisition without a contrast agent still proves the imaging plane.
            if re.search(r"(?:without|no) (?:iv |intravenous )?contrast", text):
                ambiguous = False
            add("plane:"+plane, "absent" if neg else "present", bool(ambiguous))
        else:
            uncertain.add("plane:"+plane)
    if missing:
        if words & {"comparison","prior","earlier","baseline"}:
            uncertain.add("trend")
        if words & {"size","diameter","measurement"}:
            uncertain.add("size_mm")
        if words & {"side","location","laterality"}:
            uncertain.add("side")
    if claim:
        for wordset, key in (({"stable","unchanged","increased","decreased","larger","smaller"},"trend"),
                             ({"one","only","single","solitary","two","three","four","five"},"count"),
                             ({"size","diameter","mm","cm"},"size_mm"),
                             ({"iv","intravenous"},"contrast_route")):
            if wordset & words and key not in facts:
                uncertain.add("unparsed_" + key)
        if findings and not any(k.startswith("presence:") for k in facts) and not (
                {"side","size_mm","count","trend","organ","shape"} & facts.keys()):
            uncertain.add("unparsed_subject")
    # A noun alone describes the subject, not an additional assertion of presence.
    if claim and any(w in words for w in ("images","image","views","series")) and not PLANES.search(text):
        uncertain.add("unbound_image_assertion")
    if claim and len(PLANES.findall(text)) > 1:
        uncertain.add("multiple_planes")
    if claim and words & {"no","not","without","absent"} and "absent" not in {
            v for values in facts.values() for v in values}:
        uncertain.add("negation_scope")
    if claim and len(findings) > 1:
        uncertain.add("multiple_subjects")
    if claim and (words - VOCAB - findings - set(PLANES.findall(text))):
        uncertain.add("unparsed_qualifier")
    if claim and ("and" in words or len(split_spans(span)) != 1 or asserted_steps(span)):
        uncertain.add("requires_decomposition")
    return dict(facts), uncertain, findings


def observations(text, sources, cited, *, retired=False):
    required, _, subject = extract(text, claim=True)
    seen = []
    for src in sorted(sources, key=lambda e: e["event_id"]):
        for span in split_spans(src["text"]):
            facts, uncertain, objects = extract(span)
            if subject and objects and "finding" not in subject | objects and subject.isdisjoint(objects):
                continue
            for field, wanted in required.items():
                values = facts.get(field, set())
                if not values and field not in uncertain:
                    continue
                if field in uncertain or len(values) != 1 or len(objects) > 1:
                    relation = "uncertain"
                else:
                    relation = "supports" if values == wanted else "opposes"
                seen.append(dict(event_id=src["event_id"], source_id=src["source_id"],
                    report_id=src.get("report_id",src["event_id"]), occurred_at=src["occurred_at"],
                    recorded_at=src["recorded_at"], field=field, quote=span,
                    observed=sorted(values), relation=relation,
                    cited=src["event_id"] in cited, retired=retired))
    return seen


def verify_atom(text, judgment, scope, retired_sources):
    if not isinstance(text,str) or not text.strip() or len(text)>1000:
        raise ValueError("Expected a nonempty atomic claim")
    raw, ids = judgment["evidence"], judgment["citations"]
    if raw not in CLASSES or not isinstance(ids,list) or any(not isinstance(i,str) for i in ids):
        raise ValueError("Invalid source judgment")
    cited = set(ids)
    required, uncertainty, subject = extract(text, claim=True)
    sources = scope.history.sources
    eligible = {s["event_id"] for s in sources}
    old = {s["event_id"] for s in retired_sources}
    spans = observations(text, sources, cited) + observations(text, retired_sources, cited, retired=True)
    result = dict(claim=text, reported=raw, citations=ids, spans=spans,
                  required={k:sorted(v) for k,v in required.items()}, uncertainty=sorted(uncertainty),
                  current_sources=sorted(eligible), retired_sources=sorted(old))

    def verdict(label, reason):
        return dict(result, classification=label, reason=reason)

    if cited - eligible - old:
        return verdict("insufficient","unknown_source")
    if uncertainty or not required or any(len(v)!=1 for v in required.values()):
        return verdict("unscored","outside_observation_grammar")
    subject_current = not (subject - {"finding"}) or any(
        subject & set(OBJECTS.findall(e["text"].lower())) for e in sources if e["event_id"] in cited)
    if not subject_current and not any(
            subject & set(OBJECTS.findall(e["text"].lower())) for e in retired_sources):
        return verdict("insufficient","unbound_subject")
    fields = {}
    for key in required:
        rows = [s for s in spans if s["field"] == key]
        now = [s for s in rows if not s["retired"]]
        relations = {s["relation"] for s in now}
        if {"supports","opposes"} <= relations:
            label = "conflicting"
        elif "opposes" in relations:
            label = "contradicted"
        elif "supports" in relations and any(s["relation"] == "uncertain" and not
                (gap(s["quote"]) or MISSING.search(s["quote"])) for s in now):
            label = "ambiguous"
        elif "supports" in relations:
            label = ("supported" if any(s["cited"] and s["relation"]=="supports" for s in now)
                     else "uncited")
        elif any(s["retired"] and s["relation"]=="supports" for s in rows):
            label = "outdated"
        else:
            label = "insufficient"
        fields[key] = label
    result["field_evidence"] = fields
    values = set(fields.values())
    if "conflicting" in values:
        return verdict("conflicting","current_sources_disagree")
    if "ambiguous" in values:
        return verdict("unscored","ambiguous_current_observation")
    if raw == "conflicting":
        return verdict("unscored","unresolved_model_conflict")
    if "contradicted" in values:
        return verdict("contradicted","explicit_current_opposition")
    if "outdated" in values:
        return verdict("outdated","superseded_support_only")
    if "uncited" in values or "insufficient" in values:
        return verdict("insufficient","uncited_support" if "uncited" in values else "missing_observation")
    if not subject_current:
        return verdict("insufficient","subject_only_in_history")
    if raw != "supported":
        return verdict("unscored","model_disagreement")
    return verdict("supported","all_fields_cited")
