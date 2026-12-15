"""Route evidence uncertainty and clinical decisions without approving them."""
class ApprovalGate:
    def evaluate(self, proposal, verification):
        target=proposal.get('target_state') if isinstance(proposal,dict) else None
        needs_review=verification['decision']!='accept' or target=='closed'
        return {'requires_human_review':needs_review,
                'recipient_role':'Clinical Reviewer' if needs_review else None,
                'status':'review_required' if needs_review else 'supported_research_assertion',
                'message_sent':False,'execution_performed':False}
