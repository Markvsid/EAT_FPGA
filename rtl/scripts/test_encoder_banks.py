"""Exercise every production encoder RAM geometry and its handshake semantics."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'rtl/build/encoder_banks'


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    ghdl = shutil.which('ghdl') or str(ROOT / '.tools/ghdl/ghdl-llvm-6.0.0-macos14-aarch64/bin/ghdl')
    sources = (ROOT / 'rtl/sources.f').read_text().splitlines()
    benches = ['rtl/tb/tb_attention_result_bank.vhd', 'rtl/tb/tb_encoder_lane_bank.vhd']
    hashes = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources + benches}

    def run(args, label):
        result = subprocess.run([ghdl, *args], cwd=BUILD, capture_output=True, text=True, timeout=120)
        log = result.stdout + result.stderr
        (BUILD / (label + '.log')).write_text(log)
        if result.returncode:
            raise RuntimeError(log)
        return log

    run(['-a', '--std=08', *[str(ROOT / p) for p in sources + benches]], 'analyze')
    cases = []
    log = run(['--elab-run', '--std=08', 'tb_attention_result_bank', '--assert-level=error'], 'attention')
    assert 'ATTENTION_RESULT_BANK_PASS' in log
    cases.append({'bank': 'attention_result', 'words_per_lane': 512, 'status': 'passed'})
    for words, wide in [(320, False), (1536, False), (512, True), (1024, True)]:
        label = f'lane_{words}_{str(wide).lower()}'
        log = run(['--elab-run', '--std=08', 'tb_encoder_lane_bank', f'-gG_WORDS={words}',
                   f'-gG_WIDE_READ={str(wide).lower()}', '--assert-level=error'], label)
        assert 'ENCODER_LANE_BANK_PASS' in log
        cases.append({'bank': 'encoder_lane', 'words_per_lane': words, 'wide_read': wide, 'status': 'passed'})
    assert hashes == {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in hashes}
    report = {'status': 'passed', 'cases': cases, 'source_sha256': hashes,
              'tool': subprocess.check_output([ghdl, '--version'], text=True),
              'limits': 'Behavioral RAM masks, stalls, reset retention and read-before-write collisions; no physical primitive or timing proof.'}
    (BUILD / 'encoder_bank_results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'bank_geometries': len(cases)}))


if __name__ == '__main__':
    main()
