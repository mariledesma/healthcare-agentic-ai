import copy
import unittest
from research.semantic import check
from agents.workflow_agent import WorkflowAgent
from llm.llm_client import ModelError
from run_prototype import run_pipeline
from tests.test_radiology import fixture

class Stub:
    def __init__(self,output=None,error=False):self.output=output;self.error=error;self.last_call={'status':'fixture'};self.calls=0
    def generate_json(self,*args):
        self.calls+=1
        if self.error:raise ModelError('fixture unavailable')
        return copy.deepcopy(self.output)

def judgment(verdict='supported'):
    return {'claim_id':'rationale','verdict':verdict,'evidence':[{'event_id':'e5','field':'kind','quote':'reviewed'}],
            'explanation':'Fixture judgment, not actual model evaluation.'}

class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.case,self.proposal=fixture();self.proposal['rationale']='The completed examination was reviewed.'
    def test_supported_paraphrase(self):
        r=check(self.case,self.proposal,Stub({'judgments':[judgment()]}));self.assertEqual(r['decision'],'accept')
    def test_mixed_claim_insufficient(self):
        self.proposal['rationale']+=' A new diagnosis is confirmed.'
        r=check(self.case,self.proposal,Stub({'judgments':[judgment('insufficient')]}));self.assertEqual(r['decision'],'escalate')
    def test_contradiction_rejects(self):
        r=check(self.case,self.proposal,Stub({'judgments':[judgment('contradicted')]}));self.assertEqual(r['decision'],'reject')
    def test_hallucinated_quote_escalates(self):
        j=judgment();j['evidence'][0]['quote']='never present'
        self.assertEqual(check(self.case,self.proposal,Stub({'judgments':[j]}))['decision'],'escalate')
    def test_omitted_and_duplicate_claims_escalate(self):
        for rows in ([],[judgment(),judgment()]):
            self.assertEqual(check(self.case,self.proposal,Stub({'judgments':rows}))['decision'],'escalate')
    def test_extra_claim_coverage_required(self):
        self.proposal['claims']=[{'text':'Another claim','evidence_ids':['e5']}]
        self.assertEqual(check(self.case,self.proposal,Stub({'judgments':[judgment()]}))['decision'],'escalate')
    def test_unknown_text_field_cannot_bypass(self):
        self.proposal['explanation']='invented'
        stub=Stub();self.assertEqual(check(self.case,self.proposal,stub)['decision'],'escalate');self.assertEqual(stub.calls,0)
    def test_missing_claim_citations_skip_model(self):
        self.proposal['claims']=[{'text':'The exam was performed','evidence_ids':['fabricated']}]
        stub=Stub();self.assertEqual(check(self.case,self.proposal,stub)['decision'],'escalate');self.assertEqual(stub.calls,0)
    def test_model_failure_retains_review(self):
        r=WorkflowAgent().run(self.case,self.proposal,semantic=True,client=Stub(error=True))
        self.assertEqual(r['decision'],'escalate');self.assertTrue(r['approval']['requires_human_review'])
    def test_semantics_cannot_override_closure(self):
        self.proposal['target_state']='closed';stub=Stub({'judgments':[judgment()]})
        r=WorkflowAgent().run(self.case,self.proposal,semantic=True,client=stub)
        self.assertEqual(r['decision'],'escalate');self.assertEqual(stub.calls,0)
    def test_generation_failure_escalates(self):
        r=run_pipeline(self.case,generate=True,client=Stub(error=True))
        self.assertEqual(r['decision'],'escalate');self.assertFalse(r['execution_performed'])
    def test_unsupported_target_type_fails_safely(self):
        self.proposal['target_state']=[]
        self.assertEqual(WorkflowAgent().run(self.case,self.proposal)['decision'],'reject')
    def test_full_generation_then_semantic_verification(self):
        proposal=copy.deepcopy(self.proposal);proposal['claims']=[]
        class Sequence(Stub):
            def generate_json(inner,*args):
                inner.calls+=1
                return copy.deepcopy(proposal if inner.calls==1 else {'judgments':[judgment()]})
        stub=Sequence();r=run_pipeline(self.case,generate=True,client=stub)
        self.assertEqual(stub.calls,2);self.assertEqual(r['decision'],'accept')
        self.assertEqual(r['generation']['proposal'],proposal)
        self.assertEqual(r['semantic_verification']['status'],'completed')
        self.assertEqual(len(r['trace']),4)

    def test_supported_quote_must_belong_to_claim_citations(self):
        self.proposal['evidence_ids']=['e0']
        self.assertEqual(check(self.case,self.proposal,Stub({'judgments':[judgment()]}))['decision'],'escalate')

if __name__=='__main__':unittest.main()
