"""Conservative checks of documented certainty in single-finding synthetic records."""
import re

# Deliberately bounded vocabulary. The rules compare documentation, not diagnoses.
CONCEPTS = {
    'malignancy': r'malignan(?:cy|cies|t|tly)|cancer(?:s|ous)?|carcinoma(?:s)?',
    'metastasis': r'metasta(?:sis|ses|tic)',
    'infection': r'infection(?:s)?|infected',
    'fracture': r'fracture(?:s|d)?',
}
CERTAIN = re.compile(
    r'\b(?:confirm(?:ed|s)?|diagnosed|established|definitive|proven|positive for|demonstrates?)\b', re.I)
UNCERTAIN = re.compile(
    r'\b(?:possible|possibly|suspect(?:ed)?|uncertain|indeterminate|suspicious|likely|'
    r'may|might|could|cannot|can not|not (?:excluded|ruled out)|not (?:entirely |completely )?excluded|'
    r'concern for|suggestive of|question of|rule out|evaluate for|pending|suspicion|risk of|unlikely|potential)\b', re.I)
SCOPE = re.compile(
    r'\b(?:histor\w*|previous\w*|prior|family|mother|father|other|different|formerly|'
    r'left|right|contralateral|resolved|remote)\b', re.I)
NEGATED = re.compile(r'\b(?:no|not|never|without|negative for|ruled out|unconfirmed|absent)\b', re.I)


def clauses(text):
    return [s.strip() for s in re.split(
        r'[.!?;\n,]|\b(?:but|whereas|and|however|although)\b', text, flags=re.I) if s.strip()]


def status(text, concept):
    """Only assign a polarity to a clause containing the concept in question."""
    if not re.search(r'\b(?:' + CONCEPTS[concept] + r')\b', text, re.I):
        return None
    if SCOPE.search(text) or UNCERTAIN.search(text):
        return 'unclear'
    if NEGATED.search(text):
        return 'negative'
    if CERTAIN.search(text) or re.search(r'\b(?:has|shows?|is|with|diagnosis of|diagnosis was)\b', text, re.I):
        return 'affirmative'
    return 'unspecified'


def certainty_conflicts(claims, events):
    """Require affirmative, claim-linked text for affirmative diagnostic assertions.

    Search all current report clauses for counterevidence, even when the proposal
    omits the conflicting citation. Ambiguous scope or mixed sources require review.
    """
    reports = [(event, clause) for event in events if event['kind'] == 'report'
               for clause in clauses(event['text'])]
    flags = []
    for claim in claims:
        for clause in clauses(claim['text']):
            for concept in CONCEPTS:
                assertion = status(clause, concept)
                if assertion is None:
                    continue
                mentions = [(event, text, polarity) for event, text in reports
                            if (polarity := status(text, concept))]
                negative = [(e, t) for e, t, s in mentions if s == 'negative']
                positive = [(e, t) for e, t, s in mentions if s == 'affirmative']
                unclear = any(s == 'unclear' or e.get('assertion_status', 'confirmed') != 'confirmed'
                              for e, _, s in mentions)
                if assertion == 'negative':
                    # A lack of confirmation cannot substantiate categorical absence.
                    denies_confirmation = re.search(r'\b(?:confirm\w*|diagnos\w*|establish\w*|proven)\b', clause, re.I)
                    absence = [(e, t) for e, t in negative if not re.search(
                        r'\b(?:confirm\w*|diagnos\w*|establish\w*|proven)\b', t, re.I)]
                    relevant = negative if denies_confirmation else absence
                    if any(e['event_id'] in claim['evidence_ids'] for e, _ in relevant) and not positive and not unclear:
                        continue
                    # A claim that documentation is negative may have ambiguous scope.
                    verdict, reason = 'insufficient', 'negative_claim_needs_negative_evidence'
                elif assertion == 'unclear':
                    if not SCOPE.search(clause) or not CERTAIN.search(clause):
                        continue
                    verdict, reason = 'insufficient', 'ambiguous_claim_scope'
                elif assertion == 'unspecified':
                    verdict, reason = 'insufficient', 'unclear_diagnostic_assertion'
                elif negative and not positive and not unclear:
                    verdict, reason = 'contradicted', 'explicit_diagnostic_status_conflict'
                elif negative or unclear:
                    verdict, reason = 'insufficient', 'ambiguous_scope_or_certainty'
                elif any(e['event_id'] in claim['evidence_ids'] for e, _ in positive):
                    continue
                else:
                    verdict, reason = 'insufficient', 'no_affirmative_diagnostic_evidence'
                flags.append({
                    'claim_id': claim['claim_id'], 'concept': concept,
                    'verdict': verdict, 'reason': reason,
                    'evidence': [{'event_id': e['event_id'], 'field': 'text', 'quote': t}
                                 for e, t, _ in mentions],
                })
    return flags
