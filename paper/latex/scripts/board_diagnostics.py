"""Summarize existing board records only. Run to verify the frozen diagnostics."""
import hashlib
import json
import statistics
import tarfile
from physical_evidence import DIRECTORY, REPOSITORY, load


def summarize():
    output = []
    archives = load('provenance.json')['additional_source_sha256']
    for task in ('har', 'speech'):
        ref = load(task + '.json')['results']
        name, = [n for n in archives if n.endswith('.tar.gz') and ('/speech/' in n) == (task == 'speech')]
        path = REPOSITORY / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == archives[name]
        with tarfile.open(path) as tar:
            for i, case in enumerate(ref):
                member, = [n for n in tar.getnames() if n.endswith('/'+case['case']+'.jsonl') and 'pilot' not in n]
                raw = tar.extractfile(member).read()
                assert hashlib.sha256(raw).hexdigest() == case['board_log_sha256']
                records = [json.loads(line) for line in raw.splitlines()]
                assert len(records) == case['frames']
                assert all(r['index'] == j and r['kernel_cycles'] == r['counters'][0]
                           and r['prediction'] == r['logits'].index(max(r['logits']))
                           for j, r in enumerate(records))
                labels = [r['label'] for r in records]
                correct = [r['prediction'] == r['label'] for r in records]
                assert sum(correct) == case['board_correct']
                if i == 0:
                    base_labels, base_correct = labels, correct
                assert labels == base_labels and case['input_sha256'] == ref[0]['input_sha256']
                totals = list(map(sum, zip(*(r['counters'] for r in records))))
                output.append(dict(case=case['case'], cycles=statistics.median(r['kernel_cycles'] for r in records),
                                   totals=totals[:6], gained=sum(b and not a for a,b in zip(base_correct,correct)),
                                   lost=sum(a and not b for a,b in zip(base_correct,correct))))
    return output


if __name__ == '__main__':
    assert summarize() == load('diagnostics.json')
    print('All six board logs match the diagnostic snapshot.')
