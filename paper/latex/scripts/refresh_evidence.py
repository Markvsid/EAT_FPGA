"""Explicitly refresh small paper snapshots from the frozen repository evidence."""
import json
import re
from inline_figures import generated_figures
from manuscript_evidence import generated_tables
from evidence import PROJECT, REPOSITORY, MANUSCRIPT, ACCURACY_SOURCE, accuracy_table, rtl_summary, rtl_table, sha256


def main():
    source = REPOSITORY / ACCURACY_SOURCE
    content = source.read_text()
    summary = rtl_summary()
    (PROJECT / 'data/software_accuracy.csv').write_bytes(source.read_bytes())
    (PROJECT / 'data/rtl_validation.json').write_text(json.dumps(summary, indent=2) + '\n')
    (PROJECT / 'data/provenance.json').write_text(json.dumps({
        'status': 'frozen_software_and_archived_local_rtl_only',
        'accuracy_source': str(ACCURACY_SOURCE), 'accuracy_sha256': sha256(source),
        'training_seeds': [17, 29, 43],
        'test_sets_previously_observed': True,
        'board_results_available': False,
    }, indent=2) + '\n')
    (PROJECT / 'tables/software_accuracy.tex').write_text(accuracy_table(content))
    (PROJECT / 'tables/rtl_coverage.tex').write_text(rtl_table(summary))
    for name, content in generated_tables().items():
        (PROJECT / 'tables' / name).write_text(content)
    manuscript = MANUSCRIPT.read_text()
    tables = {p.name: p.read_text() for p in (PROJECT / 'tables').glob('*.tex')}
    for kind, items in [('TABLE', tables), ('FIGURE', generated_figures())]:
        for name, content in items.items():
            pattern = (r'(^% BEGIN EVIDENCE ' + kind + ' ' + re.escape(name)
                       + r'\n).*?(^% END EVIDENCE ' + kind + ' ' + re.escape(name) + r'\n)')
            manuscript, count = re.subn(pattern, lambda m: m[1] + content + m[2], manuscript, flags=re.M | re.S)
            assert count == 1, (kind, name)
    MANUSCRIPT.write_text(manuscript)
    print('Refreshed manuscript tables from saved evidence; no experiments executed.')


if __name__ == '__main__':
    main()
