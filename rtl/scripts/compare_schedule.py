"""Compare unchanged analytical estimates with explicitly bounded HAR simulations."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive.resolve()
    estimate_path = ROOT / 'results/schedule_estimates.json'
    estimates = json.loads(estimate_path.read_text())['candidate_modes']
    rows, hashes = [], {}
    for path in sorted(archive.glob('*_results.json')):
        report = json.loads(path.read_text())
        if report['status'] != 'passed':
            continue
        for source, expected in report.get('source_sha256', {}).items():
            if digest(ROOT / source) != expected:
                raise ValueError('Stale source evidence: ' + str(path) + ': ' + source)
        cases = report.get('cases', [])
        if not isinstance(cases, list):
            continue
        for case in cases:
            name = case.get('model', case.get('case', ''))
            if not name.startswith('har_') or case.get('input_pattern', 'golden') != 'golden':
                continue
            mode = re.sub(r'_seed\d+$', '', name.removeprefix('har_'))
            if mode not in estimates:
                continue
            if 'inferences' in case:
                cycles = case['kernel_cycles_simulated']
                boundary = 'loaded_PL_kernel_excluding_loading'
            elif 'cycles_simulated' in case and 'exact_logits' in case:
                cycles = [case['cycles_simulated']]
                boundary = 'core_bench_with_simulated_services'
            else:
                continue
            hashes[path.name] = digest(path)
            predicted = estimates[mode]['estimated_cycles']
            for run, actual in enumerate(cycles):
                rows.append({'case': name, 'boundary': boundary, 'bank': case.get('bank'), 'run': run,
                             'analytical_cycles': predicted, 'rtl_cycles': actual,
                             'rtl_to_estimate_ratio': actual / predicted,
                             'absolute_error_percent_of_rtl': 100 * abs(actual-predicted) / actual})
    if not rows:
        raise ValueError('No comparable HAR golden simulations in this archive')
    result = {'status': 'uncalibrated_model_fails_template_tolerance' if any(r['absolute_error_percent_of_rtl'] > 15 for r in rows) else 'listed_cases_within_15_percent_not_independent_validation',
              'comparisons': rows, 'analytical_source_sha256': digest(estimate_path),
              'report_sha256': hashes,
              'limits': 'Original estimates unchanged. No calibrated model, held-out validation, achieved clock, milliseconds or energy. Repeated inferences are not independent measurement windows. Stall counters overlap.'}
    (archive / 'schedule_comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'comparisons': len(rows)}))


if __name__ == '__main__':
    main()
