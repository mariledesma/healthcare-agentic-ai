"""Bounded deterministic controller with an explicit, hash-linked audit trace."""
from agents.safety_agent import SafetyAgent
from policy.policy_engine import PolicyEngine
from policy.approval_gate import ApprovalGate
from research.provenance import digest
from research.semantic import check as semantic_check
import copy

class WorkflowAgent:
    def run(self, case, proposal, semantic=False, client=None):
        verification=SafetyAgent().evaluate(case,proposal)
        structural=copy.deepcopy(verification)
        semantic_result=None
        if semantic and verification['decision']=='accept':
            semantic_result=semantic_check(case,proposal,client)
            if semantic_result['decision']!='accept':
                verification['decision']=semantic_result['decision']
                verification['reasons']=['semantic_'+semantic_result['decision']]
            verification['unverified_fields']=[] if semantic_result['decision']=='accept' else ['rationale','claims']
        elif semantic:
            semantic_result={'status':'skipped','reason':'structural_gate_did_not_accept'}
        policy=PolicyEngine().evaluate(proposal)
        approval=ApprovalGate().evaluate(proposal,verification)
        trace=[]
        for tool, result in ([('verify_temporal_evidence',structural)] + ([('verify_semantic_evidence',semantic_result)] if semantic else []) + [('evaluate_policy',policy),('route_review',approval)]):
            event={'step':len(trace)+1,'tool':tool,'result_sha256':digest(result),
                   'previous_sha256':trace[-1]['event_sha256'] if trace else None}
            event['event_sha256']=digest(event);trace.append(event)
        return {**verification,'structural_verification':structural,'semantic_verification':semantic_result,
                'verification_mode':'temporal_and_semantic' if semantic else 'structured_only', 'policy':policy,'approval':approval,'trace':trace,
                'controller':'deterministic_bounded','execution_performed':False}
