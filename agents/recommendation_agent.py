"""Generate one bounded state proposal from currently available synthetic evidence."""
import copy
from pathlib import Path
from research.semantic import current_evidence
from research.radiology import inspect
from llm.llm_client import LLMClient, ModelError

SCHEMA={'type':'object','properties':{
    'finding_id':{'type':'string'},'target_state':{'type':'string','enum':['identified','recommended','ordered','scheduled','performed','reviewed','closed']},
    'evidence_ids':{'type':'array','items':{'type':'string'}},'rationale':{'type':'string'},
    'claims':{'type':'array','maxItems':12,'items':{'type':'object','properties':{'text':{'type':'string'},'evidence_ids':{'type':'array','items':{'type':'string'}}},'required':['text','evidence_ids'],'additionalProperties':False}}},
    'required':['finding_id','target_state','evidence_ids','rationale','claims'],'additionalProperties':False}

class RecommendationAgent:
    def __init__(self,client=None):self.client=client or LLMClient()
    def generate(self,case):
        inspect(case)
        try:
            proposal=self.client.generate_json((Path(__file__).resolve().parents[1]/'prompts/radiology_generator.txt').read_text(),
                {'finding_id':case['finding_id'],'as_of':case['as_of'],'events':current_evidence(case)},'radiology_proposal',SCHEMA)
            if not isinstance(proposal,dict) or set(proposal)!=set(SCHEMA['required']):raise ModelError('Malformed generated proposal')
            return {'status':'completed','proposal':proposal,'model_call':copy.deepcopy(self.client.last_call)}
        except ModelError as error:
            return {'status':'failed','proposal':None,'error':str(error),'model_call':copy.deepcopy(self.client.last_call)}
