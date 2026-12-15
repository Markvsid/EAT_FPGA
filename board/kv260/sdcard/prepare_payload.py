"""Package the archived routed build and checked frozen models for a KV260 SD card."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'rtl/scripts'))
from export_image import build, MASK64, SCHEMA
from golden.reference import IntegerEncoder

BUILD_COMMIT = '395aaba186a36a287ee2ada5cc7db814d452b288'
BUILD_PATH = 'rtl/build/kv260_resume_20261210T030620Z/'
OVERLAY_HASHES = {
    'eat_kv260.bit': '7d908ca0bcd8d67614997f8267b9b3b0cfefd07d9cd9399443ce870239f92943',
    'eat_kv260.hwh': 'e84e7bd92a33cc93fe8fb613576f9d413ad3da16ff00464d79f711335dcbe45f',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'overlay').mkdir()
    for name in [*OVERLAY_HASHES, 'README.md', 'board-carrier-lookup.patch']:
        data = subprocess.check_output(['git', 'show', BUILD_COMMIT + ':' + BUILD_PATH + name], cwd=ROOT)
        if name in OVERLAY_HASHES:
            assert digest(data) == OVERLAY_HASHES[name], name
        (out / 'overlay' / name).write_bytes(data)
    cases = []
    for workload in ['har', 'speech']:
        for mode_name in ['quality', 'balanced', 'energy_saver']:
            case = f'{workload}_{mode_name}_seed17'
            export = ROOT / 'results/alignment_study/exports' / case
            vectors = ROOT / 'results/alignment_study/test' / case / 'golden_vectors.npz'
            model, regions, _, identity = build(export)
            with np.load(vectors, allow_pickle=False) as saved:
                raw = saved['input_int8'].copy()
                expected = saved['logits'].copy()
            reference = IntegerEncoder(export, use_native=False)
            assert np.array_equal(reference.predict(raw), expected), case
            target = out / 'models' / case
            target.mkdir(parents=True)
            transfers = []
            for region in [SCHEMA['regions'][-1], *SCHEMA['regions'][:-1]]:
                kind = region['kind']
                values = regions[kind]
                if not values:
                    continue
                filename = kind.lower() + '.bin'
                data = b''.join(struct.pack('<Q', int(v) & MASK64) for v in values)
                (target / filename).write_bytes(data)
                assert list(struct.unpack('<' + 'Q' * len(values), data)) == [int(v) & MASK64 for v in values]
                transfers.append({'kind': kind, 'kind_id': next(i for i, r in enumerate(SCHEMA['regions']) if r['kind'] == kind),
                                  'offset_words': 0, 'file': filename, 'bytes': len(data), 'sha256': digest(data)})
            input_bytes = raw.astype(np.int8).tobytes(order='C')
            assert len(input_bytes) == (1152 if workload == 'har' else 2560)
            (target / 'input_int8.bin').write_bytes(input_bytes)
            (target / 'expected_logits.bin').write_bytes(expected.astype('<i4').tobytes())
            shutil.copyfile(export / 'manifest.json', target / 'export_manifest.json')
            info = {'case': case, 'bank': int(regions['PROFILE'][4]), 'mode': int(regions['PROFILE'][4]),
                    'workload': int(regions['PROFILE'][3]), 'classes': int(model['config']['classes']),
                    'abi_version': 0x00020000, 'numeric_version': 2, 'identity_sha256': identity,
                    'identity_words_le': [int.from_bytes(bytes.fromhex(identity)[i:i+4], 'little') for i in range(0, 32, 4)],
                    'input_bytes': len(input_bytes), 'input_shape': list(raw.shape),
                    'expected_logits': [int(v) for v in expected], 'transfers': transfers,
                    'golden_vectors_sha256': digest(vectors.read_bytes()),
                    'export_manifest_sha256': digest((export / 'manifest.json').read_bytes()),
                    'export_constants_sha256': digest((export / 'constants.npz').read_bytes())}
            assert info['identity_words_le'] == regions['PROFILE'][32:40]
            (target / 'case.json').write_text(json.dumps(info, indent=2) + '\n')
            cases.append(case)
            print(case, 'reference replay and packet serialization passed', flush=True)
    for name in ['run_on_board.py', 'setup_on_board.sh', 'README.md']:
        shutil.copyfile(Path(__file__).parent / name, out / name)
    provenance = {'status': 'prepared_not_executed_on_board', 'cases': cases,
                  'source_tree_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  'preparer_sha256': digest(Path(__file__).read_bytes()), 'bitstream_commit': BUILD_COMMIT,
                  'bitstream_rtl_commit': 'ed096532005e5520bd3c64df2db6fddcdb520e60',
                  'requested_clock_mhz': 100, 'accelerator_base': '0xA0000000', 'dma_base': '0xA0010000',
                  'limits': 'Archived 100 MHz bitstream predates newer main RTL. Board execution, Linux integration and driver remain unverified.'}
    (out / 'deployment.json').write_text(json.dumps(provenance, indent=2) + '\n')
    hashes = {p.relative_to(out).as_posix(): digest(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}
    (out / 'SHA256SUMS.json').write_text(json.dumps(hashes, indent=2) + '\n')
    subprocess.run([sys.executable, str(out / 'run_on_board.py'), '--verify-only'], check=True)
    print('Prepared payload:', out)


if __name__ == '__main__':
    main()
