"""Model-assisted entailment checks; citation validation is deterministic.

The model's entailment decision remains fallible. It can only restrict, never
relax, temporal governance. Reported evidence explanations are not hidden reasoning.
"""
import copy
from pathlib import Path
from research.radiology import inspect, timestamp
from llm.llm_client import LLMClient, ModelError
from research.contradictions import certainty_conflicts

ROOT=Path(__file__).resolve().parents[1]
SPAN={'type':'object','properties':{k:{'type':'string'} for k in ('event_id','field','quote')},
      'required':['event_id','field','quote'],'additionalProperties':False}
SCHEMA={'type':'object','properties':{'judgments':{'type':'array','items':{'type':'object','properties':{
    'claim_id':{'type':'string'},'verdict':{'type':'string','enum':['supported','contradicted','insufficient']},
    'evidence':{'type':'array','items':SPAN},'explanation':{'type':'string'}},
    'required':['claim_id','verdict','evidence','explanation'],'additionalProperties':False}}},
    'required':['judgments'],'additionalProperties':False}


def current_evidence(case):
    observation=inspect(case);cutoff=timestamp(case['as_of']);report=observation['current_report_id']
    return [e for e in case['events'] if e['finding_id']==case['finding_id'] and
            timestamp(e['occurred_at'])<=cutoff and timestamp(e['recorded_at'])<=cutoff and
            (e['event_id']==report if e['kind']=='report' else e.get('report_id')==report)]


def claim_items(proposal):
    allowed={'finding_id','target_state','evidence_ids','claims','rationale','requested_operation'}
    if set(proposal)-allowed:raise ValueError('Unrecognized proposal fields require review')
    items=[]
    if 'rationale' in proposal:
        if not isinstance(proposal['rationale'],str) or not proposal['rationale'].strip():raise ValueError('Invalid rationale')
        items.append({'claim_id':'rationale','text':proposal['rationale'],'evidence_ids':proposal.get('evidence_ids',[])})
    claims=proposal.get('claims',[])
    if not isinstance(claims,list) or len(claims)>12:raise ValueError('Invalid claims')
    for i,claim in enumerate(claims):
        if not isinstance(claim,dict) or set(claim)!={'text','evidence_ids'} or not isinstance(claim['text'],str) or not claim['text'].strip():
            raise ValueError('Invalid claim')
        items.append({'claim_id':f'claim_{i}',**claim})
    if any(len(c['text'])>4000 for c in items):raise ValueError('Claim text exceeds budget')
    return items



def validate_judgments(output,claims,by_id):
    if not isinstance(output,dict) or set(output)!={'judgments'} or not isinstance(output['judgments'],list):raise ValueError('Malformed semantic response')
    judgments=output['judgments'];expected={c['claim_id']:c for c in claims};seen=set()
    for row in judgments:
        if not isinstance(row,dict) or set(row)!={'claim_id','verdict','evidence','explanation'}:raise ValueError('Invalid judgment')
        cid=row['claim_id']
        if not isinstance(cid,str) or cid not in expected or cid in seen:raise ValueError('Missing or duplicate claim coverage')
        seen.add(cid)
        if row['verdict'] not in ('supported','contradicted','insufficient'):raise ValueError('Invalid verdict')
        if not isinstance(row['explanation'],str) or not row['explanation'].strip():raise ValueError('Missing explanation')
        if not isinstance(row['evidence'],list):raise ValueError('Invalid evidence spans')
        if row['verdict']!='insufficient' and not row['evidence']:raise ValueError('Missing evidence spans')
        for span in row['evidence']:
            if not isinstance(span,dict) or set(span)!={'event_id','field','quote'} or any(not isinstance(v,str) for v in span.values()):raise ValueError('Invalid span')
            event=by_id.get(span['event_id']);field=span['field'];quote=span['quote']
            if not event or not quote.strip() or field not in ('text','kind','assertion_status','reviewer_role') or not isinstance(event.get(field),str) or quote not in event[field]:
                raise ValueError('Evidence quote does not match source')
            if row['verdict']=='supported' and (span['event_id'] not in expected[cid]['evidence_ids'] or event.get('assertion_status','confirmed')!='confirmed'):
                raise ValueError('Support must cite confirmed claim-linked evidence')
    if seen!=set(expected):raise ValueError('Missing claim judgments')
    return judgments

def group_identical_claims(items):
    """Share a judgment only for identical text with common permitted citations."""
    groups = []
    for item in items:
        for representative, members in groups:
            if item['text'] != representative['text']:
                continue
            shared = [i for i in representative['evidence_ids'] if i in item['evidence_ids']]
            if shared:
                representative['evidence_ids'] = shared
                members.append(item['claim_id'])
                break
        else:
            groups.append((dict(item), [item['claim_id']]))
    return groups


def check(case, proposal, client=None):
    result = {
        'status': 'requires_review', 'decision': 'escalate', 'judgments': [],
        'scope': 'Model-assisted textual support for synthetic records.',
        'contradiction_checks': [], 'model_call': None,
    }
    try:
        claims = claim_items(proposal)
        if not claims:
            return {**result, 'status': 'not_applicable', 'decision': 'accept',
                    'reason': 'no_free_text_claims'}
        events = current_evidence(case)
        by_id = {e['event_id']: e for e in events}
        for claim in claims:
            ids = claim['evidence_ids']
            if not isinstance(ids, list) or not ids or any(
                    not isinstance(i, str) or i not in by_id for i in ids):
                raise ValueError('Missing, stale, future or wrong-finding claim citation')

        flags = certainty_conflicts(claims, events)
        result['contradiction_checks'] = flags
        client = client or LLMClient()
        catalog = [{'event_id': e['event_id'], 'field': field, 'quote': e[field]}
                   for e in events for field in ('text', 'kind', 'assertion_status', 'reviewer_role')
                   if isinstance(e.get(field), str)]

        groups = group_identical_claims(claims)
        unique = [item for item, _ in groups]
        aliases = {item['claim_id']: ids for item, ids in groups}
        if len(unique) < len(claims):
            result['shared_judgments'] = {'radiology_entailment': aliases}

        # Preserve the model assessment even when a rule overrides it.
        payload = {'as_of': case['as_of'], 'finding_id': case['finding_id'],
                   'claims': unique, 'events': events, 'quote_catalog': catalog}
        prompt = (ROOT/'prompts/semantic_verifier.txt').read_text()
        try:
            answer = client.generate_json(prompt, payload, 'radiology_entailment', SCHEMA)
        finally:
            result['model_call'] = copy.deepcopy(client.last_call)
        rows = validate_judgments(answer, unique, by_id)
        result['judgments'] = [{**row, 'claim_id': cid} for row in rows
                               for cid in aliases[row['claim_id']]]
        verdicts = {row['verdict'] for row in rows}
        result['status'] = 'completed'
        if 'contradicted' in verdicts:
            result['decision'] = 'reject'
        elif verdicts == {'supported'}:
            result['decision'] = 'accept'
    except (ModelError, ValueError, TypeError, KeyError) as error:
        result['reason'] = str(error)

    if result['contradiction_checks']:
        if 'reason' in result:
            result['model_error'] = result['reason']
        if any(f['verdict'] == 'contradicted' for f in result['contradiction_checks']):
            result['decision'] = 'reject'
        else:
            # Uncertain or missing documentation alone cannot prove a contradiction.
            result['decision'] = 'escalate'
        result['status'] = 'contradiction_guard_applied'
        result['reason'] = 'deterministic_certainty_veto'
    return result
