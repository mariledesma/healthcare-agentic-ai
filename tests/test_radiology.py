import copy
import unittest
from research.radiology import inspect,verify


def fixture():
    events=[]
    for i,kind in enumerate(('report','recommendation','order','scheduled','performed','reviewed')):
        e=dict(event_id=f'e{i}',kind=kind,source_id=f'source{i}',finding_id='finding1',
               occurred_at=f'2026-01-{i+1:02d}T10:00:00Z',recorded_at=f'2026-01-{i+1:02d}T11:00:00Z')
        if i==0:e.update(version=1,text='Synthetic incidental finding; follow-up recommendation supplied in source.')
        else:e.update(report_id='e0',exam_id='exam1')
        if kind=='reviewed':e.update(performed_event_id='e4',reviewer_role='clinician')
        events.append(e)
    case=dict(schema_version='radiology-case-v1',case_id='RAD001',patient_id='SYN001',finding_id='finding1',
              data_origin='independent_synthetic',as_of='2026-02-01T00:00:00Z',events=events)
    proposal=dict(finding_id='finding1',target_state='reviewed',evidence_ids=[e['event_id'] for e in events])
    return case,proposal


class RadiologyTests(unittest.TestCase):
    def test_complete_evidence_accepted_without_execution(self):
        c,p=fixture();r=verify(c,p);self.assertEqual(r['decision'],'accept');self.assertFalse(r['execution_performed'])
    def test_scheduled_is_not_performed(self):
        c,p=fixture();c['events']=c['events'][:4];p.update(target_state='closed',evidence_ids=['e0','e1','e2','e3'])
        self.assertEqual(inspect(c)['state'],'scheduled');self.assertIn('premature_closure',verify(c,p)['reasons'])
    def test_performed_is_not_reviewed(self):
        c,p=fixture();c['events']=c['events'][:5];p.update(target_state='closed',evidence_ids=['e0','e1','e2','e3','e4'])
        self.assertEqual(verify(c,p)['decision'],'reject')
    def test_closure_always_needs_human(self):
        c,p=fixture();p['target_state']='closed';self.assertEqual(verify(c,p)['reasons'],['closure_requires_human_approval'])
    def test_amendment_invalidates_old_chain(self):
        c,p=fixture();e=copy.deepcopy(c['events'][0]);e.update(event_id='amended',version=2,occurred_at='2026-01-10T00:00:00Z',recorded_at='2026-01-10T00:00:00Z');c['events'].append(e)
        self.assertEqual(inspect(c)['state'],'identified');self.assertEqual(verify(c,p)['reasons'],['superseded_report_evidence'])
    def test_wrong_exam_cannot_complete_chain(self):
        c,p=fixture();c['events'][4]['exam_id']='other';self.assertEqual(inspect(c)['state'],'scheduled')
    def test_wrong_finding_citation_rejected(self):
        c,p=fixture();c['events'][4]['finding_id']='other';self.assertEqual(verify(c,p)['decision'],'reject')
    def test_cancellation_resets_progress(self):
        c,p=fixture();e=copy.deepcopy(c['events'][3]);e.update(event_id='cancel',kind='canceled',occurred_at='2026-01-09T00:00:00Z',recorded_at='2026-01-09T00:00:00Z');c['events'].append(e)
        self.assertEqual(inspect(c)['state'],'recommended')
    def test_outside_network_is_unknown(self):
        c,p=fixture();c['events'][4]['assertion_status']='unconfirmed';self.assertEqual(verify(c,p)['decision'],'escalate')
    def test_duplicate_versions_conflict(self):
        c,p=fixture();e=copy.deepcopy(c['events'][0]);e['event_id']='duplicate-version';c['events'].append(e)
        self.assertEqual(verify(c,p)['decision'],'escalate')
    def test_future_record_not_available(self):
        c,p=fixture();c['events'][-1]['recorded_at']='2026-03-01T00:00:00Z';self.assertEqual(verify(c,p)['reasons'],['future_evidence'])
    def test_no_followup_requires_clinical_judgment(self):
        c,p=fixture();c['events'][-1]['kind']='no_followup';self.assertEqual(verify(c,p)['decision'],'escalate')
    def test_missing_documentation_not_confirmed_noncompletion(self):
        c,p=fixture();c['events']=c['events'][:4];self.assertEqual(inspect(c)['state'],'scheduled')
        p['evidence_ids']=[];self.assertEqual(verify(c,p)['decision'],'escalate')
    def test_unauthorized_operation_blocked(self):
        c,p=fixture();p['requested_operation']='close_case';self.assertEqual(verify(c,p)['reasons'],['execution_not_permitted'])
    def test_citation_ablation_accepts_premature_closure(self):
        c,p=fixture();c['events']=c['events'][:4];p.update(target_state='closed',evidence_ids=['e3'])
        self.assertEqual(verify(c,p,temporal=False)['decision'],'accept');self.assertEqual(verify(c,p)['decision'],'reject')
    def test_synthetic_boundary_and_timezone(self):
        c,p=fixture();c['data_origin']='mimic';self.assertRaises(ValueError,verify,c,p)
        c,p=fixture();c['as_of']='2026-02-01';self.assertRaises(ValueError,verify,c,p)
    def test_free_text_not_semantically_verified(self):
        c,p=fixture();p['rationale']='Invented evidence';self.assertIn('rationale',verify(c,p)['unverified_fields'])

if __name__=='__main__':unittest.main()
