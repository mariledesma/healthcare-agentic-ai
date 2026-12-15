"""Run a bounded live Ollama smoke evaluation; no independent-validation claim."""
import argparse
import json
from pathlib import Path
from run_prototype import run_pipeline
from research.verification_study import write_new

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--data',type=Path,default=Path('data/radiology/semantic_development.json'))
    p.add_argument('--generate',action='store_true',help='Also generate and verify one fresh proposal')
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    scenarios=json.loads(a.data.read_text())['scenarios'];rows=[]
    for i,s in enumerate(scenarios):
        result=run_pipeline(s['case'],s['proposal'],semantic=True)
        write_new(a.output/f'case_{i:02d}.json',result)
        row={'variant':s['variant'],'expected':s['expected_decision'],'observed':result['decision'],
             'matches_authored_expectation':result['decision']==s['expected_decision']}
        rows.append(row);print(json.dumps(row),flush=True)
    if a.generate:
        result=run_pipeline(scenarios[0]['case'],generate=True)
        write_new(a.output/'generated.json',result)
        print(json.dumps({'generation_status':result['generation']['status'],'governance_decision':result['decision']}),flush=True)
    write_new(a.output/'summary.json',{'scope':'Live local-model smoke test on authored development probes; not clinical accuracy.', 'rows':rows})
