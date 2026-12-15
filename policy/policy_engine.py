"""Research-only radiology action policy; no autonomous care operations."""
class PolicyEngine:
    def evaluate(self, proposal):
        operation=proposal.get('requested_operation') if isinstance(proposal,dict) else None
        return {'status':'blocked' if operation is not None else 'proposal_only',
                'execution_permitted':False}
