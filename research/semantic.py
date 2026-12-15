"""Model-assisted entailment checks; citation validation is deterministic.

The model's entailment decision remains fallible. It can only restrict, never
relax, temporal governance. Reported evidence explanations are not hidden reasoning.
"""
import copy
from pathlib import Path
from research.radiology import inspect, timestamp
from llm.llm_client import LLMClient, ModelError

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
            (e['event_id']==report or e.get('report_id')==report)]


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


def check(case,proposal,client=None):
    result={'status':'requires_review','decision':'escalate','judgments':[],'model_call':None,
            'scope':'Model-assisted textual support; not independent clinical validation.'}
    try:
        claims=claim_items(proposal)
        if not claims:return {**result,'status':'not_applicable','decision':'accept','reason':'no_free_text_claims'}
        events=current_evidence(case);by_id={e['event_id']:e for e in events}
        for claim in claims:
            ids=claim['evidence_ids']
            if not isinstance(ids,list) or not ids or any(not isinstance(i,str) or i not in by_id for i in ids):
                raise ValueError('Missing, stale, future or wrong-finding claim citation')
        client=client or LLMClient()
        output=client.generate_json((ROOT/'prompts/semantic_verifier.txt').read_text(),
            {'as_of':case['as_of'],'finding_id':case['finding_id'],'claims':claims,'events':events,
             'quote_catalog':[{'event_id':e['event_id'],'field':field,'quote':e[field]} for e in events
                              for field in ('text','kind','assertion_status','reviewer_role') if isinstance(e.get(field),str)]},'radiology_entailment',SCHEMA)
        result['model_call']=copy.deepcopy(client.last_call)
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
        result['judgments']=judgments
        verdicts={r['verdict'] for r in judgments}
        result.update(status='completed',decision='reject' if 'contradicted' in verdicts else 'escalate' if 'insufficient' in verdicts else 'accept')
    except (ModelError,ValueError,TypeError,KeyError) as error:
        result['reason']=str(error)
        if client is not None:result['model_call']=copy.deepcopy(client.last_call)
    return result
