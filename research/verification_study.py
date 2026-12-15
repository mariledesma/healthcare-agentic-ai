"""Shared artifact helpers for radiology annotation; no discharge taxonomy."""
import json
from research.radiology import validate as validate_case


def validate(data,labeled=False):
    if data.get('schema_version')!='radiology-study-v1' or not data.get('cases'):
        raise ValueError('Expected nonempty radiology-study-v1')
    seen=set();groups={}
    for case in data['cases']:
        validate_case(case['record'])
        if case['case_id'] in seen:raise ValueError('Duplicate case')
        seen.add(case['case_id'])
        if case['case_id']!=case['record']['case_id']:raise ValueError('Case mismatch')
        if case['split'] not in ('development','test'):raise ValueError('Invalid split')
        groups.setdefault(case['base_patient_id'],set()).add(case['split'])
        if not case['runs']:raise ValueError('Saved runs required')
        run_ids=set()
        for run in case['runs']:
            if run['run_id'] in run_ids:raise ValueError('Duplicate run')
            run_ids.add(run['run_id'])
            if not isinstance(run['proposals'],list):raise ValueError('Invalid proposals')
            if labeled and (len(run['labels'])!=len(run['proposals']) or any(l['support'] not in ('supported','unsupported') for l in run['labels'])):
                raise ValueError('Resolved positional labels required')
    if any(len(s)>1 for s in groups.values()):raise ValueError('Base-patient leakage')


def write_new(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
