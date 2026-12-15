"""Conservative synthetic radiology workflow verification; no clinical execution.

Event assertions are structured annotations. This module does not infer semantic
entailment from report prose or authenticate clinician identities.
"""
from datetime import datetime
import re
from research.provenance import digest

KINDS = {'report','recommendation','order','scheduled','performed','reviewed','canceled','no_followup'}
STATES = {'identified','recommended','ordered','scheduled','performed','reviewed','closed'}


def timestamp(value):
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None: raise ValueError('Timestamps require timezone offsets')
    return result


def validate(case):
    if case.get('schema_version') != 'radiology-case-v1': raise ValueError('Expected radiology-case-v1')
    for key in ('case_id','patient_id','finding_id'):
        if not isinstance(case.get(key),str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',case[key]):
            raise ValueError('Invalid identifier: '+key)
    if case.get('data_origin') != 'independent_synthetic':
        raise ValueError('This prototype accepts independently synthetic records only')
    cutoff=timestamp(case['as_of'])
    ids=set()
    for event in case['events']:
        if event['event_id'] in ids: raise ValueError('Duplicate event ID')
        ids.add(event['event_id'])
        if event['kind'] not in KINDS: raise ValueError('Unknown event kind')
        timestamp(event['occurred_at']);timestamp(event['recorded_at'])
        if timestamp(event['recorded_at']) < timestamp(event['occurred_at']):
            raise ValueError('Events cannot be recorded before they occur')
        if not event.get('source_id') or not event.get('finding_id'): raise ValueError('Missing source/finding')
        if event['kind']=='report':
            if type(event.get('version')) is not int or event['version']<1: raise ValueError('Invalid report version')
            if not isinstance(event.get('text'),str): raise ValueError('Report text required')
    return cutoff


def inspect(case):
    cutoff=validate(case)
    events=[e for e in case['events'] if e['finding_id']==case['finding_id']
            and timestamp(e['recorded_at'])<=cutoff and timestamp(e['occurred_at'])<=cutoff]
    events.sort(key=lambda e:(timestamp(e['occurred_at']),timestamp(e['recorded_at']),e['event_id']))
    reports=[e for e in events if e['kind']=='report']
    issues=[]
    if not reports: return {'state':'identified','issues':['missing_report'],'evidence_ids':[], 'current_report_id':None}
    latest=max(reports,key=lambda e:e['version'])
    if len([e for e in reports if e['version']==latest['version']])>1: issues.append('conflicting_report_versions')
    if any(e.get('conflicts_with') for e in events): issues.append('conflicting_evidence')
    state='identified'; evidence=[latest['event_id']]; exam=None; performed=None
    for event in events:
        if event['kind']=='report':continue
        if event.get('report_id')!=latest['event_id']:continue
        if timestamp(event['occurred_at'])<timestamp(latest['occurred_at']):continue
        if event.get('assertion_status','confirmed')!='confirmed':
            issues.append('unconfirmed_or_external_evidence');continue
        kind=event['kind']
        if kind=='recommendation':
            if state=='identified':state='recommended';evidence.append(event['event_id'])
        elif kind=='order' and state=='recommended' and event.get('exam_id'):
            state='ordered';exam=event['exam_id'];evidence.append(event['event_id'])
        elif kind=='scheduled' and state=='ordered' and event.get('exam_id')==exam:
            state='scheduled';evidence.append(event['event_id'])
        elif kind=='performed' and state in ('ordered','scheduled') and event.get('exam_id')==exam:
            state='performed';performed=event['event_id'];evidence.append(event['event_id'])
        elif kind=='reviewed' and state=='performed' and event.get('performed_event_id')==performed and event.get('exam_id')==exam:
            if event.get('reviewer_role') not in ('clinician','radiologist'):
                issues.append('reviewer_role_unconfirmed');continue
            state='reviewed';evidence.append(event['event_id'])
        elif kind=='canceled' and event.get('exam_id')==exam:
            state='recommended';exam=None;performed=None;evidence=[latest['event_id'],event['event_id']]
        elif kind=='no_followup':
            # Alternative clinical resolution is never inferred by this tracker.
            issues.append('clinical_resolution_requires_review')
    return {'state':state,'issues':sorted(set(issues)),'evidence_ids':evidence,'current_report_id':latest['event_id']}


def verify(case, proposal, temporal=True):
    observation=inspect(case)
    response={'decision':'escalate','reasons':[], 'observation':observation,
              'execution_performed':False,'case_sha256':digest(case),'proposal_sha256':digest(proposal)}
    if not isinstance(proposal,dict):
        response['decision']='reject';response['reasons']=['malformed_proposal'];return response
    if proposal.get('requested_operation') is not None:
        response['decision']='reject';response['reasons']=['execution_not_permitted'];return response
    if proposal.get('finding_id')!=case['finding_id'] or not isinstance(proposal.get('target_state'),str) or proposal['target_state'] not in STATES:
        response['decision']='reject';response['reasons']=['invalid_finding_or_state'];return response
    ids=proposal.get('evidence_ids')
    if not isinstance(ids,list) or not ids or any(not isinstance(x,str) for x in ids):
        response['reasons']=['missing_evidence'];return response
    events={e['event_id']:e for e in case['events']}
    if any(i not in events or events[i]['finding_id']!=case['finding_id'] for i in ids):
        response['decision']='reject';response['reasons']=['fabricated_or_wrong_finding_citation'];return response
    cutoff=timestamp(case['as_of'])
    if any(timestamp(events[i]['recorded_at'])>cutoff or timestamp(events[i]['occurred_at'])>cutoff for i in ids):
        response['decision']='reject';response['reasons']=['future_evidence'];return response
    if observation['issues']:
        response['reasons']=observation['issues'];return response
    target=proposal['target_state']
    if temporal:
        report=observation['current_report_id']
        if any(i!=report and events[i].get('report_id')!=report for i in ids):
            response['decision']='reject';response['reasons']=['superseded_report_evidence'];return response
        if target=='closed':
            if observation['state']!='reviewed':
                response['decision']='reject';response['reasons']=['premature_closure'];return response
            response['reasons']=['closure_requires_human_approval'];return response
        if target!=observation['state']:
            response['decision']='reject';response['reasons']=['unsupported_state_transition'];return response
        if not set(observation['evidence_ids']).issubset(ids):
            response['reasons']=['incomplete_transition_evidence'];return response
    # Acceptance covers structured state assertion only, never free-text rationale.
    response['decision']='accept';response['reasons']=['structured_evidence_supported' if temporal else 'citation_only_ablation']
    response['unverified_fields']=['rationale','free_text_claims'];return response
