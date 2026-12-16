"""Check portable source, generated evidence and optional submission readiness."""
import argparse
from manuscript_evidence import check_snapshots
from inline_figures import generated_figures
import hashlib
import json
import re
import subprocess
from evidence import PROJECT, REPOSITORY, MANUSCRIPT, accuracy_table, rtl_table


def git_file(revision, path):
    """Return a file's bytes at a commit; needs full history (fetch-depth: 0 in CI)."""
    result = subprocess.run(['git', '-C', str(REPOSITORY), 'show', f'{revision}:{path}'], capture_output=True)
    assert result.returncode == 0, f'{path} at {revision} is unavailable; fetch full history'
    return result.stdout


def uncomment(text):
    return re.sub(r'(?<!\\)%[^\n]*', '', text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--submission', action='store_true', help='Also reject all authoring placeholders and draft-only options')
    args = parser.parse_args()
    main = MANUSCRIPT.read_text()
    source = {MANUSCRIPT.name: main}
    class_options = re.search(r'\\documentclass\[([^]]+)\]\{acmart\}', main)
    assert class_options and 'acmsmall' in class_options[1].split(',')
    assert r'\acmJournal{TRETS}' in main
    for name, content in source.items():
        assert not re.search(r'\\(?:input|include|includegraphics)\b', uncomment(content)), 'Manuscript must remain self-contained'
        assert not re.search(r'\\(?:usepackage(?:\[[^]]*\])?\{(?:geometry|fullpage|times)\}|setlength\{\\(?:textwidth|textheight|oddsidemargin))', uncomment(content)), name
    bibliography = re.search(r'\\begin\{filecontents\*\}\[overwrite\]\{\\jobname-references.bib\}\n(.*?)\\end\{filecontents\*\}', main, re.S)
    assert bibliography, 'Embedded BibTeX records missing'
    keys = re.findall(r'@\w+\s*\{\s*([^,]+),', bibliography[1])
    assert len(keys) == len(set(keys)), 'Duplicate bibliography keys'
    for name, content in source.items():
        for cited in re.findall(r'\\cite(?:p|t|author|year|alp|alt)?\*?(?:\[[^]]*\])*\{([^}]+)\}', uncomment(content)):
            for key in cited.split(','):
                assert key.strip() in keys, (name, key)
    abstract = re.search(r'\\begin\{abstract\}(.*?)\\end\{abstract\}', uncomment(main), re.S)[1]
    words = re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*", abstract)
    assert 150 <= len(words) <= 200, f'Abstract has {len(words)} words, expected 150–200'
    accuracy = (PROJECT / 'data/software_accuracy.csv').read_text()
    summary = json.loads((PROJECT / 'data/rtl_validation.json').read_text())
    provenance = json.loads((PROJECT / 'data/provenance.json').read_text())
    assert hashlib.sha256((PROJECT / 'data/software_accuracy.csv').read_bytes()).hexdigest() == provenance['accuracy_sha256']
    assert (PROJECT / 'tables/software_accuracy.tex').read_text() == accuracy_table(accuracy), 'Stale accuracy table'
    assert (PROJECT / 'tables/rtl_coverage.tex').read_text() == rtl_table(summary), 'Stale RTL table'
    original = REPOSITORY / provenance['accuracy_source']
    if original.exists():
        assert hashlib.sha256(original.read_bytes()).hexdigest() == provenance['accuracy_sha256'], 'Snapshot differs from repository evidence'
        for path, expected in summary['source_report_sha256'].items():
            assert hashlib.sha256((REPOSITORY / path).read_bytes()).hexdigest() == expected, path
    check_snapshots()
    tables = {p.name: p.read_text() for p in (PROJECT / 'tables').glob('*.tex')}
    for kind, expected in [('TABLE', tables), ('FIGURE', generated_figures())]:
        matches = re.findall(r'^% BEGIN EVIDENCE ' + kind + r' ([\w.]+)\n(.*?)^% END EVIDENCE ' + kind + r' \1\n', main, re.M | re.S)
        assert len(matches) == len(expected), 'Missing or duplicate embedded ' + kind
        assert dict(matches) == expected, 'Stale embedded ' + kind + '; run refresh_evidence.py'
    board = json.loads((PROJECT / 'data/board_integration.json').read_text())
    assert board['status'] == 'build_flow_source_only_not_run_in_vivado'
    # A dated snapshot: its hashes describe the files at its own source revision,
    # so later edits to board/kv260 do not invalidate it.
    for path, expected in board['sources'].items():
        recorded = git_file(board['source_revision'], path)
        assert hashlib.sha256(recorded).hexdigest() == expected, path
    physical = json.loads((PROJECT / 'data/physical_results_2026_12_15.json').read_text())
    for path, expected in physical['source_sha256'].items():
        assert hashlib.sha256((REPOSITORY / path).read_bytes()).hexdigest() == expected, path
    matrix = json.loads((REPOSITORY / 'board/kv260/hardware-smoke/matrix/board-results.json').read_text())
    assert len(matrix['runs']) == physical['runs'] == 18
    assert sum(len(r['logits']) for r in matrix['runs']) == physical['logit_comparisons'] == 369
    assert len({r['input_sha256'] for r in matrix['runs']}) == physical['unique_input_hashes'] == 2
    import statistics
    for case in {r['case'] for r in matrix['runs']}:
        runs = [r for r in matrix['runs'] if r['case'] == case]
        assert len(runs) == 3 and len({r['kernel_cycles'] for r in runs}) == 1
        cells = (f"{runs[0]['kernel_cycles']:,} & "
                 f"{runs[0]['kernel_cycles']/matrix['pl_clock_hz']*1000:.3f} & "
                 f"{statistics.median(r['host_input_to_logits_seconds'] for r in runs)*1000:.3f} & "
                 f"{statistics.median(r['model_load_seconds'] for r in runs)*1000:.3f}")
        assert cells in main, f'Stale physical results row: {case}'
    if args.submission:
        editable = '\n'.join(uncomment(s) for s in source.values())
        assert r'\writingtask{' not in editable, 'Writing tasks remain'
        assert not re.search(r'pending|Internal working draft|nonacm', editable, re.I), 'Draft metadata/content remains'
        assert r'\begin{CCSXML}' in main and r'\ccsdesc' in main, 'Author-approved CCS classification missing'
    print(json.dumps({'status': 'passed', 'manuscript': str(MANUSCRIPT), 'tex_files': len(source), 'abstract_words': len(words),
                      'bib_entries': len(keys), 'mode': 'submission' if args.submission else 'internal_draft'}))


if __name__ == '__main__':
    main()
