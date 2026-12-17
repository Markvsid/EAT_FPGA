"""Dated physical-board evidence; no new experiments or silent snapshot refresh."""
import hashlib
import json
import re
from evidence import PROJECT, REPOSITORY

DIRECTORY = PROJECT / 'data/physical_2026_12_16'


def load(name):
    return json.loads((DIRECTORY / name).read_text())


def implementation(kind):
    utilization = (DIRECTORY / f'{kind}_utilization.rpt').read_text()
    if kind == 'board':
        # The routed report is hierarchical, with one full-design top row.
        top = next(line for line in utilization.splitlines()
                   if line.startswith('|') and line.split('|')[1].strip() == 'eat_kv260_bd_wrapper')
        cells = [c.strip() for c in top.split('|')[1:-1]]
        used = [int(cells[2]), int(cells[6]), int(cells[7]) + int(cells[8])/2,
                int(cells[9]), int(cells[10])]
        assert used[2].is_integer()
        capacities = [117120, 234240, 144, 64, 1248]
        rows = [(label, int(value), cap, round(100*value/cap, 2))
                for label, value, cap in zip(['LUTs', 'Registers', 'BRAM tiles', 'UltraRAM', 'DSPs'], used, capacities)]
    else:
        labels = [('CLB LUTs*', 'LUTs'), ('CLB Registers', 'Registers'),
                  ('Block RAM Tile', 'BRAM tiles'), ('URAM', 'UltraRAM'), ('DSPs', 'DSPs')]
        rows = []
        for source, label in labels:
            line = next(line for line in utilization.splitlines()
                        if line.startswith('|') and line.split('|')[1].strip() == source)
            cells = [c.strip() for c in line.split('|')[1:-1]]
            rows.append((label, int(cells[1]), int(cells[4]), float(cells[5])))
    timing = (DIRECTORY / f'{kind}_timing.rpt').read_text()
    match = re.search(r'^\s*(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(\d+)\s+(\d+)\s+(-?\d+\.\d+)', timing, re.M)
    assert match, kind
    return rows, {'wns': float(match[1]), 'tns': float(match[2]),
                  'failing': int(match[3]), 'whs': float(match[5])}


def check_physical_snapshots():
    provenance = load('provenance.json')
    for name, spec in provenance['snapshots'].items():
        assert hashlib.sha256((DIRECTORY / name).read_bytes()).hexdigest() == spec['sha256'], name
        original = REPOSITORY / spec['source']
        if original.exists():
            assert hashlib.sha256(original.read_bytes()).hexdigest() == spec['sha256'], spec['source']
    for name, expected in provenance['additional_source_sha256'].items():
        original = REPOSITORY / name
        if original.exists():
            assert hashlib.sha256(original.read_bytes()).hexdigest() == expected, name
    archives = [REPOSITORY / n for n in provenance['additional_source_sha256'] if n.endswith('.tar.gz')]
    if all(path.exists() for path in archives):
        from board_diagnostics import summarize
        assert summarize() == load('diagnostics.json')
    har, speech, audit = load('har.json')['results'], load('speech.json')['results'], load('speech_audit.json')
    modes = ['quality', 'balanced', 'energy_saver']
    expected = [f'{workload}_{mode}_seed17' for workload in ['har', 'speech'] for mode in modes]
    assert [r['case'] for r in har + speech] == expected
    assert [r['case'] for r in load('power.json')] == expected
    assert [r['case'] for r in load('arm.json')['fixture_comparison']] == expected
    assert sum(r['frames'] for r in har + speech) == 41856
    assert sum(r['logit_comparisons'] for r in har) == 53046
    assert all(r['mismatching_logits'] == 0 for r in har)
    assert sum(r['logit_comparisons'] for r in audit) == 1155525
    assert all(r['mismatching_logits'] == 0 and r['clips'] == 11005 for r in audit)
    assert {r['case'] for r in audit} == {r['case'] for r in speech}
    assert len(load('power.json')) == 6
    assert all(len(r['windows']) == 5 for r in load('power.json'))


def tables(make_table):
    result = {}
    modes = ['Quality', 'Balanced', 'Energy-Saver']
    har, speech = load('har.json')['results'], load('speech.json')['results']
    rows = []
    for workload, records in [('HAR', har), ('Speech', speech)]:
        for mode, r in zip(modes, records):
            rows.append(f"{workload} & {mode} & {r['board_correct']:,}/{r['frames']:,} & "
                        f"{100*r['board_accuracy']:.2f} & {r['kernel_median_ms']:.3f} & "
                        f"{r['host_input_to_logits_median_ms']:.3f} & {r['host_input_to_logits_p95_ms']:.3f}")
    result['board_full_test.tex'] = make_table(
        'Physical KV260 full official test partitions, seed 17, source \\texttt{0420fff}, 99,999,999 Hz. '
        'Accuracy is against dataset labels. Kernel and host median/p95 times are milliseconds. '
        'Host spans prepared-input DMA through score readback and excludes preprocessing and model loading.',
        'tab:board-full-test', 'llrrrrr',
        r'Workload & Mode & Correct/total & Acc. (\%) & Kernel & Host & Host p95', rows)
    rows = []
    for i, item in enumerate(load('diagnostics.json')):
        case = (har + speech)[i]
        cycles, count, macs, bubble, memory, nonlinear = item['totals']
        assert item['case'] == case['case'] and count == case['frames']
        assert item['gained'] - item['lost'] == case['board_correct'] - (har + speech)[i-i%3]['board_correct']
        paired = f"{item['gained']}/{item['lost']}" if i%3 else '--'
        rows.append(f"{'HAR' if i < 3 else 'Speech'} & {modes[i%3]} & {item['cycles']/1e6:.3f} & "
                    f"{macs/cycles:.3f} & {100*bubble/cycles:.1f} & {100*memory/cycles:.1f} & "
                    f"{100*nonlinear/cycles:.1f} & {paired}")
    result['diagnostics.tex'] = make_table(
        'Full board logs at seed 17. Cycles are medians in millions. Products per cycle and '
        'diagnostic event percentages use totals over the partition. Event columns overlap. '
        'Gains/losses count examples corrected or newly misclassified relative to Quality.',
        'tab:diagnostics', 'llrrrrrr', r'Task & Mode & Cycles & MAC/cycle & Bubble & Mem. & Nonlin. & $+/-$', rows)
    power = load('power.json')
    rows = []
    for workload, records in [('HAR', power[:3]), ('Speech', power[3:])]:
        quality = records[0]['median_millijoules_per_inference']
        for mode, r in zip(modes, records):
            energy = r['median_millijoules_per_inference']
            samples = [w['millijoules_per_inference'] for w in r['windows']]
            rows.append(f"{workload} & {mode} & {r['mean_watts']:.4f} & {energy:.2f} & {min(samples):.2f}--{max(samples):.2f} & {100*(1-energy/quality):.2f}")
    result['som_energy.tex'] = make_table(
        'Older build \\texttt{395aaba}: VCC\\_SOM rail telemetry at INA260 U14, '
        'five windows of 20 repeated fixture inferences per case. Power is the mean of window-average '
        'watts; energy is median window-integrated millijoules per inference, including idle draw. '
        'Reduction compares each mode with its workload\\textquotesingle s Quality mode. Whole-board input energy is unmeasured.',
        'tab:som-energy', 'llrrrr', r'Task & Mode & Mean W & Median mJ & Range (mJ) & Saving (\%)', rows)
    rows = []
    for i, r in enumerate(load('arm.json')['fixture_comparison']):
        fpga = r['fpga_smoke_median_host_input_to_logits_ms']
        rows.append(f"{'HAR' if i < 3 else 'Speech'} & {modes[i%3]} & {r['arm_median_ms']:.3f} & "
                    f"{r['arm_p95_ms']:.3f} & {fpga:.3f} & {r['arm_median_ms']/fpga:.3f}")
    result['arm_comparison.tex'] = make_table(
        'Prepared-fixture comparison on the same KV260. Single-core Arm reference: 50 timed repeats per case '
        'after three warmups. FPGA: median host input-to-logits time from three smoke passes on '
        '\\texttt{0420fff}. All times are milliseconds; speedup is CPU median divided by FPGA median. '
        'Neither interval includes preprocessing or model setup.',
        'tab:arm-comparison', 'llrrrr', r'Workload & Mode & Arm median & Arm p95 & FPGA host & Speedup', rows)
    board, bt = implementation('board')
    synth, st = implementation('synthesis')
    rows = []
    for (label, bu, cap, bp), (sl, su, sc, sp) in zip(board, synth):
        assert label == sl and cap == sc
        rows.append(f'{label} & {bu:,} ({bp:.2f}\\%) & {su:,} ({sp:.2f}\\%)')
    rows += [f"Setup WNS & ${bt['wns']:+.3f}$ ns & ${st['wns']:+.3f}$ ns",
             f"Hold WHS & ${bt['whs']:+.3f}$ ns & ${st['whs']:+.3f}$ ns",
             f"Failing setup endpoints & {bt['failing']} & {st['failing']}"]
    result['current_implementation.tex'] = make_table(
        'Separate implementation boundaries: routed full PS/DMA system \\texttt{0420fff} at 10 ns '
        'in Vivado 2025.2, and accelerator-wrapper OOC synthesis \\texttt{b5c6743} at 5 ns in Vivado '
        '2025.2.1. The latter excludes PS/DMA infrastructure and does not establish routed 200 MHz operation.',
        'tab:current-implementation', 'lrr', 'Metric & Routed system (10 ns) & OOC synthesis (5 ns)', rows)
    return result
