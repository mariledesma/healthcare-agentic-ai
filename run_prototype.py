"""Run radiology governance on synthetic evidence and a saved proposal."""
import argparse
import json
from pathlib import Path
from agents.workflow_agent import WorkflowAgent
from evaluation.audit_logger import AuditLogger


def run_pipeline(case,proposal,audit_directory=None):
    result=WorkflowAgent().run(case,proposal)
    if audit_directory:
        AuditLogger(audit_directory).log(case['case_id'],'RadiologyGovernance','verify',result['decision'],result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scenario',type=Path)
    parser.add_argument('--audit-directory',type=Path)
    args=parser.parse_args()
    scenario=json.loads(args.scenario.read_text())
    print(json.dumps(run_pipeline(scenario['case'],scenario['proposal'],args.audit_directory),indent=2))
