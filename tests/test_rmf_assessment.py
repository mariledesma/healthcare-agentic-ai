import copy
import json
from pathlib import Path
import unittest
from research.rmf_assessment import assess
from research.verification_study import evaluate, implementation
from tests.test_verification_study import dataset

ROOT = Path(__file__).resolve().parents[1]


class RiskAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads((ROOT/'governance/rmf_profile.json').read_text())
        self.report = evaluate(dataset())

    def test_missing_approvals_never_pass(self):
        result = assess(self.profile, self.report)
        self.assertTrue(all(c['status'] == 'not_assessed' for c in result['criteria']))
        self.assertEqual(result['decision'], 'human_risk_review_required')
        self.assertTrue(all(not r['owner_assigned'] for r in result['risks']))

    def test_development_evidence_cannot_satisfy_criteria(self):
        for c in self.profile['criteria']:
            c.update(threshold=.5, approved_by='test-fixture', approved_at='2026-11-10')
        result = assess(self.profile, self.report)
        self.assertTrue(all(c['status'] == 'not_assessed' for c in result['criteria']))

    def test_stale_code_report_marked(self):
        self.report['implementation_sha256'] = {}
        self.assertFalse(assess(self.profile, self.report)['context']['implementation_matches'])

    def test_threshold_comparison_does_not_authorize_deployment(self):
        self.report['split'] = 'test'
        self.profile['independent_review_record'] = 'unit-test-declaration-not-real-review'
        self.profile['criteria'] = [dict(id='test',arm='full_review',metric='required_tasks_retained',
            direction='at_least', threshold=.5, approved_by='fixture', approved_at='2026-11-10')]
        result = assess(self.profile, self.report)
        self.assertEqual(result['criteria'][0]['status'], 'within_threshold')
        self.assertEqual(result['decision'], 'human_risk_review_required')
        self.profile['criteria'][0]['direction'] = 'at_most'
        self.assertEqual(assess(self.profile, self.report)['criteria'][0]['status'], 'outside_threshold')

    def test_invalid_threshold_and_path_rejected(self):
        self.profile['criteria'][0]['threshold'] = float('nan')
        with self.assertRaises(ValueError): assess(self.profile, self.report)
        self.profile['criteria'][0]['threshold'] = None
        self.profile['risks'][0]['evidence_paths'] = ['../outside-project']
        with self.assertRaises(ValueError): assess(self.profile, self.report)

    def test_missing_artifact_is_visible(self):
        self.profile['risks'][0]['evidence_paths'] = ['does-not-exist.json']
        result = assess(self.profile, self.report)
        self.assertFalse(result['risks'][0]['evidence'][0]['exists'])

    def test_zero_denominator_remains_unassessed(self):
        self.report['split'] = 'test'
        self.profile['independent_review_record'] = 'fixture'
        self.profile['criteria'] = [dict(id='test',arm='full_review',metric='unsupported_allowed_rate',
            direction='at_most', threshold=.1, approved_by='fixture', approved_at='2026-11-10')]
        self.assertEqual(assess(self.profile, self.report)['criteria'][0]['status'], 'not_assessed')


if __name__ == '__main__': unittest.main()
