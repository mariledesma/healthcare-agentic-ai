"""Evidence inventory for a project-authored NIST AI RMF profile, not certification."""
import argparse
import json
import math
from pathlib import Path
from research.provenance import digest
from research.verification_study import implementation, write_new

ROOT = Path(__file__).resolve().parents[1]


def assess(profile, report, root=ROOT):
    if profile.get('schema_version') != 'project-rmf-profile-v1':
        raise ValueError('Unsupported risk profile')
    if report.get('schema_version') != 'verification-report-v1':
        raise ValueError('Expected a verification study report')
    ids = [r['risk_id'] for r in profile['risks']]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Risk IDs must be nonempty and unique')
    risks = []
    for risk in profile['risks']:
        evidence = []
        for relative in risk['evidence_paths']:
            path = (root / relative).resolve()
            if not path.is_relative_to(root.resolve()):
                raise ValueError('Evidence paths must stay inside the project')
            evidence.append({'path': relative, 'exists': path.is_file()})
        risks.append({'risk_id': risk['risk_id'], 'nist_subcategories': risk['nist_subcategories'],
                      'owner_assigned': bool(risk.get('assigned_owner')),
                      'status': risk['status'], 'evidence': evidence,
                      'residual_risk': risk['residual_risk'], 'next_action': risk['next_action']})
    current = report.get('implementation_sha256') == implementation()
    context = {'held_out_test': report.get('split') == 'test', 'implementation_matches': current,
               'independent_review_documented': bool(profile.get('independent_review_record'))}
    criteria = []
    for criterion in profile['criteria']:
        if criterion['direction'] not in ('at_most', 'at_least'):
            raise ValueError('Unknown threshold direction')
        value = report.get('summary', {}).get(criterion['arm'], {}).get(criterion['metric'], {}).get('case_macro_mean')
        threshold = criterion.get('threshold')
        if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                                      or not math.isfinite(threshold) or not 0 <= threshold <= 1):
            raise ValueError('Rate thresholds must be finite numbers in [0, 1]')
        reason = None
        if threshold is None or not criterion.get('approved_by') or not criterion.get('approved_at'):
            reason = 'Project risk tolerance has not been approved and recorded'
        elif not all(context.values()):
            reason = 'Held-out, current, independently reviewed evidence is incomplete'
        elif value is None:
            reason = 'Metric is unmeasured or its denominator is zero'
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError('Invalid report metric')
        met = None if reason else (value <= threshold if criterion['direction'] == 'at_most' else value >= threshold)
        criteria.append({**criterion, 'observed_case_macro_mean': value,
                         'status': 'not_assessed' if reason else ('within_threshold' if met else 'outside_threshold'),
                         'reason': reason})
    return {'schema_version': 'project-rmf-assessment-v1', 'profile_sha256': digest(profile),
            'study_report_sha256': digest(report), 'context': context, 'risks': risks, 'criteria': criteria,
            'decision': 'human_risk_review_required',
            'limitations': ['Evidence-path existence does not establish control effectiveness.',
                'Thresholds and owner/reviewer records are project declarations, not authenticated approvals.',
                'Point estimates require review alongside uncertainty, sample size, and failure severity.',
                'This inventory does not authorize deployment or assess legal compliance or NIST certification.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, default=ROOT/'governance/rmf_profile.json')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = assess(json.loads(args.profile.read_text()), json.loads(args.report.read_text()))
    write_new(args.output, result)
    print(json.dumps({'decision': result['decision'], 'context': result['context'],
                      'criteria_status': {c['id']: c['status'] for c in result['criteria']}}, indent=2))


if __name__ == '__main__':
    main()
