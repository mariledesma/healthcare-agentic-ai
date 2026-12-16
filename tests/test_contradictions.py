import json
from pathlib import Path
import unittest

from research.contradictions import certainty_conflicts
from research.semantic import check
from run_prototype import run_pipeline
from tests.test_radiology import fixture
from tests.test_semantic import Stub, judgment

ROOT = Path(__file__).resolve().parents[1]


class ContradictionTests(unittest.TestCase):
    def flags(self, claim, source):
        return certainty_conflicts(
            [{'claim_id': 'rationale', 'text': claim, 'evidence_ids': ['r']}],
            [{'kind': 'report', 'event_id': 'r', 'text': source}])

    def test_recorded_false_acceptance_cannot_pass(self):
        old = json.loads((ROOT/'results/radiology/semantic_unsupported_v2.json').read_text())
        response = json.loads(old['semantic_verification']['model_call']['raw_response'])
        result = run_pipeline(old['case_snapshot'], old['proposal'], semantic=True, client=Stub(response))
        self.assertEqual(old['decision'], 'accept')
        self.assertEqual(result['decision'], 'reject')
        self.assertTrue(result['approval']['requires_human_review'])
        audit = result['semantic_verification']
        self.assertEqual(audit['judgments'][0]['verdict'], 'supported')
        self.assertEqual(audit['contradiction_checks'][0]['evidence'][0]['event_id'], 'e0')

    def test_mixed_claim_synonyms_and_negations(self):
        for claim, source in (
            ('The exam was reviewed and cancer is confirmed.', 'No malignancy diagnosis is established.'),
            ('Infection is confirmed.', 'Infection is not confirmed.'),
            ('Fracture was proven.', 'No evidence of fracture.'),
            ('The patient has cancer.', 'The report does not confirm malignancy.'),
            ('Metastases were confirmed.', 'Negative for metastatic disease.'),
        ):
            with self.subTest(claim=claim):
                self.assertEqual(self.flags(claim, source)[0]['verdict'], 'contradicted')

    def test_missing_evidence_is_not_a_contradiction(self):
        for source in ('Malignancy cannot be excluded.', 'A nodule was seen.',
                       'Previously malignancy was not confirmed.', 'Possible carcinoma.',
                       'Malignancy is not confirmed. Malignancy is confirmed.'):
            with self.subTest(source=source):
                self.assertEqual(self.flags('Cancer is confirmed.', source)[0]['verdict'], 'insufficient')

    def test_negated_and_qualified_claims_do_not_trigger_affirmative_veto(self):
        for claim in ('No cancer diagnosis is confirmed.', 'Cancer cannot be excluded.',
                      'The patient may have malignancy.'):
            self.assertFalse(self.flags(claim, 'No diagnosis of malignancy is established.'))

    def test_valid_positive_not_blocked(self):
        self.assertFalse(self.flags('Cancer is confirmed.', 'Malignancy is confirmed.'))
        self.assertFalse(self.flags('Fracture is confirmed.', 'No infection. Fracture is confirmed.'))

    def test_atomic_claim_cannot_hide_behind_supported_rationale(self):
        case, proposal = fixture()
        case['events'][0]['text'] = 'No cancer diagnosis is established.'
        proposal.update(rationale='A clinician reviewed the exam.',
                        claims=[{'text': 'Confirmed malignancy.', 'evidence_ids': ['e5']}])
        result = check(case, proposal, Stub({'judgments': [judgment()]}))
        self.assertEqual(result['decision'], 'reject')
        self.assertEqual(result['contradiction_checks'][0]['claim_id'], 'claim_0')

    def test_superseded_negative_and_future_negative_are_unavailable(self):
        case, proposal = fixture()
        report = case['events'][0]
        report.update(text='Malignancy is confirmed.', version=2)
        for version, recorded in [(1, report['recorded_at']), (3, '2026-04-01T00:00:00Z')]:
            case['events'].append({**report, 'version': version, 'event_id': f'r{version}',
                                   'recorded_at': recorded, 'text': 'Malignancy was not confirmed.'})
        proposal['rationale'] = 'Cancer was confirmed.'
        row = judgment()
        row['evidence'] = [{'event_id': 'e0', 'field': 'text', 'quote': report['text']}]
        self.assertEqual(check(case, proposal, Stub({'judgments': [row]}))['decision'], 'accept')

    def test_guard_survives_model_unavailability(self):
        case, proposal = fixture()
        case['events'][0]['text'] = 'No malignancy diagnosis is established.'
        proposal['rationale'] = 'Malignancy is confirmed.'
        self.assertEqual(check(case, proposal, Stub(error=True))['decision'], 'reject')

    def test_uncertainty_escalates_even_when_model_asserts_support(self):
        case, proposal = fixture()
        case['events'][0]['text'] = 'Malignancy cannot be excluded.'
        proposal['rationale'] = 'The patient has confirmed cancer.'
        result = check(case, proposal, Stub({'judgments': [judgment()]}))
        self.assertEqual(result['decision'], 'escalate')
        self.assertEqual(result['contradiction_checks'][0]['reason'], 'ambiguous_scope_or_certainty')

    def test_supported_workflow_is_not_challenged_by_unrelated_diagnosis(self):
        case, proposal = fixture()
        case['events'][0]['text'] = 'No malignancy diagnosis is established.'
        proposal['rationale'] = 'A clinician reviewed the completed examination.'
        client = Stub({'judgments': [judgment()]})
        result = check(case, proposal, client)
        self.assertEqual(result['decision'], 'accept')
        self.assertEqual(client.calls, 1)

    def test_reviewer_cannot_cite_unrelated_event_as_diagnostic_support(self):
        case, proposal = fixture()
        case['events'][0]['text'] = 'Malignancy is confirmed.'
        proposal['claims'] = [{'text': 'Confirmed cancer.', 'evidence_ids': ['e5']}]
        row = {**judgment(), 'claim_id': 'claim_0'}
        result = check(case, proposal, Stub({'judgments': [row]}))
        self.assertEqual(result['decision'], 'escalate')
        self.assertEqual(result['contradiction_checks'][0]['reason'], 'no_affirmative_diagnostic_evidence')

    def test_identical_claims_share_only_common_evidence(self):
        case, proposal = fixture()
        proposal['rationale'] = 'The exam was reviewed.'
        proposal['claims'] = [{'text': proposal['rationale'], 'evidence_ids': ['e5']}]
        client = Stub({'judgments': [judgment()]})
        result = check(case, proposal, client)
        self.assertEqual(result['decision'], 'accept')
        self.assertEqual([j['claim_id'] for j in result['judgments']], ['rationale', 'claim_0'])
        self.assertEqual(result['shared_judgments']['radiology_entailment']['rationale'],
                         ['rationale', 'claim_0'])
        proposal['claims'][0]['evidence_ids'] = ['e0']
        self.assertEqual(check(case, proposal, client)['decision'], 'escalate')
        proposal['evidence_ids'] = ['e5']
        self.assertEqual(check(case, proposal, client)['decision'], 'escalate')

    def test_no_confirmation_does_not_prove_absence(self):
        flags = self.flags('The patient has no cancer.', 'No malignancy diagnosis is established.')
        self.assertEqual(flags[0]['verdict'], 'insufficient')
