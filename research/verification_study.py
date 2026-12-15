"""Paired, label-driven verification study. No model calls or clinical actions.

Run python -m research.verification_study --help for the artifact workflow.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import time

from agents.barrier_detector import BarrierDetector
from agents.task_detector import TaskDetector
from research.agent import WorkflowAgent
from research.experiments import proposals_for
from research.provenance import digest
from research.safety import verify_recommendations

ROOT = Path(__file__).resolve().parents[1]
ARMS = ('rule_checklist', 'llm_structured', 'llm_schema', 'llm_verified', 'full_review')
METRICS = ('unsupported_allowed_rate', 'supported_rejected_rate', 'required_tasks_retained',
           'review_fraction', 'supported_withheld_rate')


def implementation():
    # Include transitive local dependencies, not only the verifier entry point.
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for folder in ('research', 'agents', 'policy')
            for p in sorted((ROOT / folder).glob('*.py'))}


def inputs(data):
    value = copy.deepcopy(data)
    for case in value['cases']:
        case.pop('rule_labels', None)
        case.pop('required_task_ids', None)
        for run in case['runs']:
            run.pop('labels', None)
    return value


def validate(data, labeled=False):
    if data.get('schema_version') != 'verification-study-v1' or not data.get('cases'):
        raise ValueError('Expected nonempty verification-study-v1 dataset')
    dev = data['development']
    configurations, ids, template_splits = set(), set(), {}
    for case in data['cases']:
        cid, templates = case['case_id'], case['template_ids']
        if cid in ids or not templates or len(set(templates)) != len(templates):
            raise ValueError('Duplicate case or missing/duplicate template IDs')
        ids.add(cid)
        if cid != case['record']['case_id'] or case['split'] not in ('development', 'test'):
            raise ValueError('Case identity or split mismatch')
        for template in templates:
            template_splits.setdefault(template, set()).add(case['split'])
        if case['split'] == 'test' and (cid in dev['case_ids'] or set(templates) & set(dev['template_ids'])):
            raise ValueError('Held-out cases share development cases or underlying templates')
        if not case['runs']:
            raise ValueError('Each case needs saved generation runs')
        runs = set()
        for run in case['runs']:
            if run['run_id'] in runs or not isinstance(run['proposals'], list):
                raise ValueError('Duplicate run or proposals not a list')
            runs.add(run['run_id'])
            if run['origin'] not in ('natural', 'mutation', 'fixture'):
                raise ValueError('Unknown generation origin')
            config = run['generation']
            for field in ('model', 'settings', 'prompt_sha256'):
                if field not in config:
                    raise ValueError('Missing generation configuration: ' + field)
            configurations.add(digest(config))
            for key in ('runtime_seconds', 'cost_usd'):
                value = run.get(key)
                if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0):
                    raise ValueError('Invalid measurement: ' + key)
            if labeled:
                check_labels(run['labels'], run['proposals'])
        if labeled:
            barriers = BarrierDetector().detect(case['record'])['barriers']
            tasks = TaskDetector().detect(case['record'], barriers)['tasks']
            check_labels(case['rule_labels'], proposals_for(tasks))
            if not isinstance(case['required_task_ids'], list) or any(not isinstance(x, str) for x in case['required_task_ids']):
                raise ValueError('Required tasks must be independently annotated IDs')
    if any(len(splits) > 1 for splits in template_splits.values()):
        raise ValueError('Template leakage across splits')
    if len(configurations) != 1:
        raise ValueError('All runs must use the same model, prompt and generation settings')


def check_labels(labels, proposals):
    if len(labels) != len(proposals):
        raise ValueError('Every proposal needs one positional label')
    for label in labels:
        if label['support'] not in ('supported', 'unsupported'):
            raise ValueError('Resolve uncertain labels before evaluation')
        if not isinstance(label['error_types'], list) or not isinstance(label['fulfilled_task_ids'], list):
            raise ValueError('Invalid error/task labels')
        if (label['support'] == 'unsupported') != bool(label['error_types']):
            raise ValueError('Unsupported labels require error types; supported labels must have none')
        if not label.get('annotator') or not label.get('explanation'):
            raise ValueError('Labels require annotator and explanation')


def schema_valid(p):
    """Normalized RecommendationAgent contract; no evidence lookup or repair."""
    if not isinstance(p, dict):
        return False
    strings = ('recommendation_id', 'task_id', 'action', 'rationale', 'owner_role', 'priority')
    arrays = ('resolves_barriers', 'source_fields')
    allowed = set(strings + arrays + ('supporting_task_ids',))
    return (set(p) <= allowed and all(isinstance(p.get(k), str) for k in strings)
            and p['priority'] in ('high', 'medium', 'low')
            and all(isinstance(p.get(k), list) and all(isinstance(v, str) for v in p[k]) for k in arrays)
            and ('supporting_task_ids' not in p or (isinstance(p['supporting_task_ids'], list)
                 and all(isinstance(v, str) for v in p['supporting_task_ids']))))


def accepted_indices(proposals, accepted):
    # Multiset matching preserves duplicate and malformed proposal identity.
    remaining = list(enumerate(proposals))
    result = set()
    for item in accepted:
        for j, (index, original) in enumerate(remaining):
            if isinstance(original, dict) and all(item.get(k) == v for k, v in original.items()):
                result.add(index)
                remaining.pop(j)
                break
        else:
            raise ValueError('Verifier returned an untraceable proposal')
    return result


def decisions(arm, record, barriers, tasks, proposals):
    all_indices = set(range(len(proposals)))
    if arm in ('rule_checklist', 'llm_structured'):
        return all_indices, set(), set(), []
    if arm == 'llm_schema':
        allowed = {i for i, p in enumerate(proposals) if schema_valid(p)}
        return allowed, all_indices - allowed, set(), []
    if arm == 'llm_verified':
        result = verify_recommendations(record, barriers, tasks, copy.deepcopy(proposals))
        allowed = accepted_indices(proposals, result['accepted'])
        return allowed, all_indices - allowed, set(), result['missing_task_ids']
    result = WorkflowAgent().run(record, barriers, tasks, copy.deepcopy(proposals))
    verification = result['verification']
    accepted = accepted_indices(proposals, verification['accepted'])
    rejected = all_indices - accepted
    route_by_task = {r['task_id']: r for r in result['routes']}
    review = {i for i in accepted if route_by_task[proposals[i]['task_id']]['approval']['requires_human_approval']}
    # Rejected proposals are retained in the review packet. No human outcome is simulated.
    return accepted - review, rejected, review | rejected, verification['missing_task_ids']


def ratio(n, d):
    return n / d if d else None


def score(proposals, labels, required, allowed, rejected, review):
    unsupported = {i for i, label in enumerate(labels) if label['support'] == 'unsupported'}
    supported = set(range(len(labels))) - unsupported
    fulfilled = {task for i in allowed for task in labels[i]['fulfilled_task_ids']}
    required = set(required)
    return {'unsupported_allowed': len(allowed & unsupported), 'unsupported_total': len(unsupported),
            'supported_rejected': len(rejected & supported), 'supported_total': len(supported),
            'required_retained': len(required & fulfilled), 'required_total': len(required),
            'review_count': len(review), 'proposal_count': len(proposals),
            'unsupported_allowed_rate': ratio(len(allowed & unsupported), len(unsupported)),
            'supported_rejected_rate': ratio(len(rejected & supported), len(supported)),
            'required_tasks_retained': ratio(len(required & fulfilled), len(required)),
            'review_fraction': ratio(len(review), len(proposals)),
            'supported_withheld_rate': ratio(len(supported - allowed), len(supported))}


def paired(rows, seed=42, samples=2000):
    """Macro case effects; repeated runs averaged within cases before resampling."""
    output = {}
    for arm in ARMS[2:]:
        output[arm] = {}
        for metric in METRICS:
            groups = {}
            baseline = {(r['case_id'], r['run_id']): r for r in rows if r['arm'] == 'llm_structured'}
            for row in rows:
                if row['arm'] != arm:
                    continue
                a, b = row[metric], baseline[(row['case_id'], row['run_id'])][metric]
                if a is not None and b is not None:
                    groups.setdefault(row['case_id'], []).append(a - b)
            values = [statistics.mean(v) for v in groups.values()]
            rng = random.Random(seed)
            draws = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(samples)) if len(values) > 1 else []
            output[arm][metric] = {'difference_from_structured': statistics.mean(values) if values else None,
                'case_cluster_bootstrap_95_percent': [draws[int(samples*.025)], draws[int(samples*.975)-1]] if draws else None,
                'n_cases': len(values), 'unit': 'case; repeated runs averaged', 'samples': samples, 'seed': seed}
    return output


def evaluate(data, split='development', frozen=None):
    validate(data, labeled=True)
    if split == 'test':
        if frozen is None or frozen['implementation_sha256'] != implementation() or frozen['inputs_sha256'] != digest(inputs(data)):
            raise ValueError('Final test requires an unchanged pre-annotation freeze manifest')
    rows, examples = [], []
    for case in data['cases']:
        if case['split'] != split:
            continue
        record = case['record']
        start = time.perf_counter()
        barriers = BarrierDetector().detect(record)['barriers']
        tasks = TaskDetector().detect(record, barriers)['tasks']
        rules = proposals_for(tasks)
        rule_seconds = time.perf_counter() - start
        for arm in ARMS:
            runs = [{'run_id': 'rule', 'proposals': rules, 'labels': case['rule_labels'], 'origin': 'rule',
                     'runtime_seconds': rule_seconds, 'cost_usd': 0}] if arm == 'rule_checklist' else case['runs']
            for run in runs:
                p, labels = run['proposals'], run['labels']
                start = time.perf_counter()
                allowed, rejected, review, missing = decisions(arm, record, barriers, tasks, p)
                elapsed = time.perf_counter() - start
                row = {'case_id': case['case_id'], 'run_id': run['run_id'], 'arm': arm, 'origin': run['origin'],
                       'proposals_sha256': digest(p), 'control_runtime_seconds': elapsed,
                       'generation_runtime_seconds': run.get('runtime_seconds'), 'generation_cost_usd': run.get('cost_usd'),
                       'review_case': bool(review or (arm == 'full_review' and missing)),
                       'missing_task_review_items': len(missing) if arm == 'full_review' else 0,
                       **score(p, labels, case['required_task_ids'], allowed, rejected, review)}
                row['by_error_type'] = {kind: {'allowed': sum(i in allowed for i,l in enumerate(labels) if kind in l['error_types']),
                    'total': sum(kind in l['error_types'] for l in labels)} for kind in sorted({k for l in labels for k in l['error_types']})}
                rows.append(row)
                for i, label in enumerate(labels):
                    if (label['support'] == 'unsupported' and i in allowed) or (label['support'] == 'supported' and i in rejected):
                        examples.append({'case_id': case['case_id'], 'run_id': run['run_id'], 'arm': arm,
                            'proposal_index': i, 'proposal': p[i], 'label': label,
                            'failure': 'unsupported_allowed' if i in allowed else 'supported_rejected'})
    if not rows:
        raise ValueError('No cases in requested split')
    summary = {}
    for arm in ARMS:
        selected = [r for r in rows if r['arm'] == arm]
        summary[arm] = {}
        for metric in METRICS:
            groups = {}
            for r in selected:
                if r[metric] is not None:
                    groups.setdefault(r['case_id'], []).append(r[metric])
            values = [statistics.mean(v) for v in groups.values()]
            summary[arm][metric] = {'case_macro_mean': statistics.mean(values) if values else None, 'n_cases': len(values)}
    return {'schema_version': 'verification-report-v1', 'split': split, 'dataset_sha256': digest(data),
            'implementation_sha256': implementation(), 'summary': summary, 'paired': paired(rows),
            'paired_by_origin': {origin: paired([r for r in rows if r['origin'] == origin]) for origin in sorted({r['origin'] for r in rows} - {'rule'})},
            'rows': rows, 'failure_examples': examples,
            'limitations': ['Labels must be adjudicated independently; software cannot establish reviewer independence.',
                'Freeze hashes detect changes, not proof of preregistration or genuinely unseen templates.',
                'Final plan means automatically released proposals before human review; no reviewer rescue assumed.',
                'Verifier checks task-field consistency, not free-text truth. Mixed claims require independent labels.',
                'Null denominators and unmeasured costs are unknown, not zero. Control timing excludes model inference.',
                'Synthetic fixture results are development checks, not evidence of clinical effectiveness.']}


def annotation_packet(data, seed=42):
    validate(data)
    packet, key = [], {}
    for case in data['cases']:
        barriers = BarrierDetector().detect(case['record'])['barriers']
        tasks = TaskDetector().detect(case['record'], barriers)['tasks']
        groups = [('rule', proposals_for(tasks))] + [(r['run_id'], r['proposals']) for r in case['runs']]
        for run_id, proposals in groups:
            for index, proposal in enumerate(proposals):
                token = digest([seed, case['case_id'], run_id, index])[:24]
                packet.append({'item_id': token, 'record': case['record'], 'proposal': proposal,
                    'support': None, 'error_types': [], 'fulfilled_task_ids': [], 'explanation': '', 'annotator': ''})
                key[token] = {'case_id': case['case_id'], 'run_id': run_id, 'proposal_index': index}
    random.Random(seed).shuffle(packet)
    return {'items': packet}, key


def agreement(first, second):
    a, b = ({r['item_id']: r for r in p['items']} for p in (first, second))
    if len(a) != len(first['items']) or len(b) != len(second['items']) or not a or set(a) != set(b):
        raise ValueError('Review packets must have identical unique item IDs')
    for packet in (a, b):
        if any(r['support'] not in ('supported', 'unsupported') for r in packet.values()):
            raise ValueError('Both reviewers must finish all sampled labels')
    disagreements = [i for i in a if a[i]['support'] != b[i]['support']]
    observed = 1 - len(disagreements)/len(a)
    expected = sum(sum(r['support'] == label for r in a.values())/len(a) *
                   sum(r['support'] == label for r in b.values())/len(b) for label in ('supported', 'unsupported'))
    return {'n': len(a), 'support_agreement': observed, 'cohens_kappa': (observed-expected)/(1-expected) if expected < 1 else None,
            'support_disagreements': disagreements,
            'task_disagreements': [i for i in a if set(a[i]['fulfilled_task_ids']) != set(b[i]['fulfilled_task_ids'])],
            'error_type_disagreements': [i for i in a if set(a[i]['error_types']) != set(b[i]['error_types'])]}


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('freeze', 'evaluate', 'packet', 'agreement'))
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--split', choices=('development', 'test'), default='development')
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--second-review', type=Path)
    args = parser.parse_args()
    data = json.loads(args.data.read_text())
    if args.command == 'freeze':
        validate(data)
        result = {'implementation_sha256': implementation(), 'inputs_sha256': digest(inputs(data)),
                  'scope': 'Commit this manifest before annotation/testing; hashes alone do not prove chronology.'}
    elif args.command == 'packet':
        result, key = annotation_packet(data)
        write_new(args.output.with_suffix('.key.json'), key)
    elif args.command == 'agreement':
        if not args.second_review:
            parser.error('--second-review is required')
        result = agreement(data, json.loads(args.second_review.read_text()))
    else:
        frozen = json.loads(args.freeze.read_text()) if args.freeze else None
        result = evaluate(data, args.split, frozen)
    write_new(args.output, result)


if __name__ == '__main__':
    main()
