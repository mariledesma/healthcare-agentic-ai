"""Verify a saved radiology proposal or generate and verify one with local Ollama."""
import argparse
import json
from pathlib import Path
from agents.workflow_agent import WorkflowAgent
from evaluation.audit_logger import AuditLogger
from research.radiology import validate
from research.provenance import digest
from research.verification_study import write_new


def run_pipeline(case,proposal=None,audit_directory=None,semantic=False,generate=False,client=None):
    validate(case)
    generation=None
    if generate:
        from agents.recommendation_agent import RecommendationAgent
        generation=RecommendationAgent(client).generate(case)
        proposal=generation['proposal']
        semantic=True
    result=WorkflowAgent().run(case,proposal,semantic=semantic,client=client)
    if generation and generation['status']=='failed':
        result.update(decision='escalate',reasons=['generation_failed'])
        result['approval'].update(requires_human_review=True,status='review_required',recipient_role='Clinical Reviewer')
        event={'step':len(result['trace'])+1,'tool':'route_generation_failure',
               'result_sha256':digest({'generation':generation,'approval':result['approval']}),
               'previous_sha256':result['trace'][-1]['event_sha256']}
        event['event_sha256']=digest(event);result['trace'].append(event)
    result.update(generation=generation,proposal=proposal,case_snapshot=case)
    result['artifact_sha256']=digest(result)
    if audit_directory:
        AuditLogger(audit_directory).log(case['case_id'],'RadiologyGovernance','verify',result['decision'],result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scenario',type=Path)
    parser.add_argument('--audit-directory',type=Path)
    parser.add_argument('--semantic',action='store_true',help='Verify all saved free-text claims using Ollama')
    parser.add_argument('--generate',action='store_true',help='Generate a fresh proposal, then apply temporal and semantic verification')
    parser.add_argument('--output',type=Path,help='Save an immutable run artifact to a fresh path')
    args=parser.parse_args()
    if args.output and args.output.exists():parser.error('Output already exists; choose a fresh path')
    scenario=json.loads(args.scenario.read_text())
    result=run_pipeline(scenario['case'],scenario.get('proposal'),args.audit_directory,args.semantic,args.generate)
    if args.output:write_new(args.output,result)
    print(json.dumps(result,indent=2))
