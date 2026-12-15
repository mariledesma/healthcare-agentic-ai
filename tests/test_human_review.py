import copy
import unittest
from research.human_review import prepare, score, render
from research.provenance import digest
from tests.test_verification_study import dataset


class HumanReviewTests(unittest.TestCase):
    def setUp(self):
        self.packet, self.key = prepare(dataset())
        token = self.packet['cases'][0]['item_id']
        self.session = {'schema_version':'human-review-session-v1','packet_sha256':digest(self.packet),
            'reviewer_id':'test-fixture','complete':True,'responses':[{'item_id':token,
            'active_seconds':12,'wall_seconds':15,'interrupted':True,
            'judgments':[{'support':'supported','decision':'keep','reason':'Authored test only'}]}],
            'feedback':{'evidence_clarity':4,'mental_effort':2,'confidence':4,
                'difficulties':'Fixture','reliance':'Fixture','improvements':'Fixture'}}

    def test_reference_agreement_and_time(self):
        result=score(self.packet,self.key,self.session)
        self.assertEqual(result['reference_agreement'],1)
        self.assertEqual(result['active_review_seconds_total'],12)
        self.assertIsNone(result['unsupported_detection'])
        self.assertEqual(result['reference_status'],'provisional_development_labels')

    def test_no_label_leakage_in_instrument(self):
        html=render(self.packet)
        self.assertNotIn('unit-test-author',html)
        self.assertNotIn('fulfilled_task_ids',html)
        self.assertNotIn('reference_explanation',html)

    def test_source_cannot_inject_script(self):
        self.packet['cases'][0]['record']['note']='</script><script>alert(1)</script>'
        self.assertNotIn('</script><script>alert',render(self.packet))

    def test_one_run_per_case(self):
        data=dataset();run=copy.deepcopy(data['cases'][0]['runs'][0]);run['run_id']='second'
        data['cases'][0]['runs'].append(run)
        packet,_=prepare(data)
        self.assertEqual(len(packet['cases']),1)

    def test_uncertain_stays_in_denominator(self):
        self.session['responses'][0]['judgments'][0]['support']='uncertain'
        result=score(self.packet,self.key,self.session)
        self.assertEqual(result['reference_agreement'],0)
        self.assertEqual(result['uncertain_count'],1)

    def test_duplicate_or_mismatched_responses_rejected(self):
        self.session['responses']*=2
        with self.assertRaises(ValueError):score(self.packet,self.key,self.session)
        self.session['responses']=self.session['responses'][:1]
        self.session['packet_sha256']='changed'
        with self.assertRaises(ValueError):score(self.packet,self.key,self.session)

    def test_invalid_timing_rejected(self):
        for value in (-1,float('nan'),20,True):
            self.session['responses'][0]['active_seconds']=value
            with self.assertRaises(ValueError):score(self.packet,self.key,self.session)

    def test_partial_export_does_not_claim_completion(self):
        self.session.update(responses=[],complete=False,feedback=None)
        result=score(self.packet,self.key,self.session)
        self.assertFalse(result['complete'])
        self.assertIsNone(result['reference_agreement'])

    def test_qualitative_feedback_required_and_preserved(self):
        result=score(self.packet,self.key,self.session)
        self.assertEqual(result['qualitative_feedback'],self.session['feedback'])
        self.session['feedback']['reliance']=''
        with self.assertRaises(ValueError):score(self.packet,self.key,self.session)

    def test_wrong_supported_decision_counted(self):
        self.session['responses'][0]['judgments'][0]['decision']='reject'
        self.assertEqual(score(self.packet,self.key,self.session)['supported_rejected'],1)


if __name__=='__main__':unittest.main()
