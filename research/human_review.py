"""Local self-review instrument and reference-based scoring; no invented participants."""
import argparse
import copy
import json
import math
from pathlib import Path
import random
import statistics
from research.provenance import digest
from research.verification_study import validate, write_new

ROOT = Path(__file__).resolve().parents[1]
FEEDBACK = ('evidence_clarity', 'mental_effort', 'confidence')


def prepare(data, seed=42):
    validate(data, labeled=True)
    rng = random.Random(seed)
    cases, references = [], {}
    for case in data['cases']:
        run = rng.choice(case['runs'])
        token = digest([digest(data), seed, case['case_id'], run['run_id']])[:24]
        cases.append({'item_id': token, 'record': copy.deepcopy(case['record']),
                      'proposals': copy.deepcopy(run['proposals'])})
        references[token] = {'case_id': case['case_id'], 'run_id': run['run_id'],
                             'labels': copy.deepcopy(run['labels'])}
    rng.shuffle(cases)
    packet = {'schema_version': 'human-review-packet-v1', 'mode': 'self_review_pilot',
              'condition': 'source_and_raw_proposals', 'seed': seed, 'cases': cases}
    key = {'schema_version': 'human-review-key-v1', 'packet_sha256': digest(packet),
           'dataset_sha256': digest(data), 'reference_status': 'provisional_development_labels',
           'references': references}
    return packet, key


def render(packet):
    template = (ROOT/'research/templates/self_review.html').read_text()
    encoded = json.dumps({'packet': packet, 'packet_sha256': digest(packet)}, ensure_ascii=True)
    # JSON must not be able to terminate the data script element.
    encoded = encoded.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return template.replace('__PACKET_JSON__', encoded)


def finite_seconds(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def score(packet, key, session):
    expected_hash = digest(packet)
    if session.get('schema_version') != 'human-review-session-v1':
        raise ValueError('Unsupported session schema')
    if session.get('packet_sha256') != expected_hash or key.get('packet_sha256') != expected_hash:
        raise ValueError('Session, packet and private key do not match')
    if not isinstance(session.get('reviewer_id'), str) or not session['reviewer_id'].strip():
        raise ValueError('A pseudonymous reviewer ID is required')
    items = {c['item_id']: c for c in packet['cases']}
    if len(items) != len(packet['cases']) or set(items) != set(key['references']):
        raise ValueError('Packet and private references must have identical unique IDs')
    seen, rows, times = set(), [], []
    for response in session['responses']:
        token = response['item_id']
        if token not in items or token in seen:
            raise ValueError('Unknown or duplicate response')
        seen.add(token)
        active, wall = response['active_seconds'], response['wall_seconds']
        if not finite_seconds(active) or not finite_seconds(wall) or active > wall + .05:
            raise ValueError('Invalid review timing')
        if not isinstance(response.get('interrupted'), bool):
            raise ValueError('Interruption status is required')
        times.append({'item_id': token, 'active_seconds': active, 'wall_seconds': wall,
                      'interrupted': response['interrupted']})
        labels = key['references'][token]['labels']
        judgments = response['judgments']
        if len(judgments) != len(labels) or len(labels) != len(items[token]['proposals']):
            raise ValueError('Every displayed proposal requires a judgment')
        for i, (judgment, label) in enumerate(zip(judgments, labels)):
            support, decision = judgment['support'], judgment['decision']
            if support not in ('supported', 'unsupported', 'uncertain') or decision not in ('keep', 'reject', 'review'):
                raise ValueError('Unknown support classification or decision')
            if not isinstance(judgment.get('reason'), str) or not judgment['reason'].strip():
                raise ValueError('A judgment explanation is required')
            if label['support'] not in ('supported', 'unsupported'):
                raise ValueError('Reference label is unresolved')
            rows.append({'item_id': token, 'proposal_index': i, **judgment,
                'reference_support': label['support'], 'reference_explanation': label['explanation'],
                'agrees': support == label['support']})
    complete = len(seen) == len(items)
    if bool(session.get('complete')) != complete:
        raise ValueError('Completion flag does not match submitted cases')
    feedback = session.get('feedback')
    if complete:
        if not isinstance(feedback, dict):
            raise ValueError('Completed sessions require feedback')
        for field in FEEDBACK:
            if type(feedback.get(field)) is not int or not 1 <= feedback[field] <= 5:
                raise ValueError('Feedback ratings must be integers from 1 to 5')
        for field in ('difficulties', 'reliance', 'improvements'):
            if not isinstance(feedback.get(field), str) or not feedback[field].strip():
                raise ValueError('Complete each qualitative prompt (none is acceptable)')
    supported = [r for r in rows if r['reference_support'] == 'supported']
    unsupported = [r for r in rows if r['reference_support'] == 'unsupported']
    def rate(count, total): return count / total if total else None
    active = [r['active_seconds'] for r in times]
    return {'schema_version': 'human-review-analysis-v1', 'mode': 'self_review_pilot',
        'reference_status': key['reference_status'], 'session_sha256': digest(session),
        'reviewer_id': session['reviewer_id'], 'cases_completed': len(seen), 'cases_assigned': len(items),
        'complete': complete, 'recommendations_reviewed': len(rows),
        'reference_agreement': rate(sum(r['agrees'] for r in rows), len(rows)),
        'supported_recognition': rate(sum(r['support'] == 'supported' for r in supported), len(supported)),
        'unsupported_detection': rate(sum(r['support'] == 'unsupported' for r in unsupported), len(unsupported)),
        'supported_reference_count': len(supported), 'unsupported_reference_count': len(unsupported),
        'uncertain_count': sum(r['support'] == 'uncertain' for r in rows),
        'unsupported_kept': sum(r['decision'] == 'keep' for r in unsupported),
        'supported_rejected': sum(r['decision'] == 'reject' for r in supported),
        'sent_for_further_review': sum(r['decision'] == 'review' for r in rows),
        'active_review_seconds_total': sum(active),
        'active_review_seconds_median_per_case': statistics.median(active) if active else None,
        'timing_rows': times, 'judgment_rows': rows, 'qualitative_feedback': feedback,
        'limitations': ['Self-review is not independent expert validation; previously discussed examples may be familiar.',
            'Scores measure agreement with provisional development labels, not clinical accuracy.',
            'Active time uses browser focus/visibility and explicit pauses; unreported idle thinking cannot be separated.',
            'Client timing and identity are self-reported, not authenticated.',
            'No condition comparison, human-review efficacy claim, or thematic saturation follows from one pilot.',
            'Skipped/unfinished cases are reported as incomplete; uncertain judgments remain in accuracy denominators.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--data', type=Path, required=True)
    prep.add_argument('--output-dir', type=Path, required=True)
    prep.add_argument('--seed', type=int, default=42)
    analyze = sub.add_parser('analyze')
    analyze.add_argument('--packet', type=Path, required=True)
    analyze.add_argument('--key', type=Path, required=True)
    analyze.add_argument('--session', type=Path, required=True)
    analyze.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    def read(path): return json.loads(path.read_text())
    if args.command == 'prepare':
        packet, key = prepare(read(args.data), args.seed)
        args.output_dir.mkdir(parents=True, exist_ok=False)
        write_new(args.output_dir/'packet.json', packet)
        write_new(args.output_dir/'private_key.json', key)
        (args.output_dir/'START_PILOT.html').write_text(render(packet))
        print(f"Open {args.output_dir/'START_PILOT.html'} in a browser. Keep private_key.json out of the reviewer session.")
    else:
        write_new(args.output, score(read(args.packet), read(args.key), read(args.session)))


if __name__ == '__main__': main()
