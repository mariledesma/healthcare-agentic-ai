"""Bounded deterministic controller with an explicit, hash-linked audit trace."""
from agents.safety_agent import SafetyAgent
from policy.policy_engine import PolicyEngine
from policy.approval_gate import ApprovalGate
from research.provenance import digest

class WorkflowAgent:
    def run(self, case, proposal):
        verification=SafetyAgent().evaluate(case,proposal)
        policy=PolicyEngine().evaluate(proposal)
        approval=ApprovalGate().evaluate(proposal,verification)
        trace=[]
        for tool, result in [('verify_temporal_evidence',verification),('evaluate_policy',policy),('route_review',approval)]:
            event={'step':len(trace)+1,'tool':tool,'result_sha256':digest(result),
                   'previous_sha256':trace[-1]['event_sha256'] if trace else None}
            event['event_sha256']=digest(event);trace.append(event)
        return {**verification,'policy':policy,'approval':approval,'trace':trace,
                'controller':'deterministic_bounded','execution_performed':False}
