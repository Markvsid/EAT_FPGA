"""Explain partner source fingerprints without weakening checkpoint reuse guards."""
import hashlib
import json
import shutil
from tempfile import TemporaryDirectory

from export_image import build
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    reports = []
    for name in ['KV260_encoder_results.json', 'KV260_wrapper_attempt.json']:
        source = ROOT / 'rtl/docs/handoffs' / name
        record = json.loads(source.read_text())
        matches = {'exact_bytes': [], 'crlf_variant_only': [], 'unexplained': []}
        for path, expected in record['source_sha256'].items():
            data = (ROOT / path).read_bytes()
            if hashlib.sha256(data).hexdigest() == expected:
                kind = 'exact_bytes'
            elif hashlib.sha256(data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')).hexdigest() == expected:
                kind = 'crlf_variant_only'
            else:
                kind = 'unexplained'
            matches[kind].append(path)
        reports.append({'report': str(source.relative_to(ROOT)), 'matches': matches})
    images = []
    encoder = json.loads((ROOT / 'rtl/docs/handoffs/KV260_encoder_results.json').read_text())
    for case in encoder['cases']:
        export = ROOT / 'results/alignment_study/exports' / case['model']
        current = build(export)[3]
        with TemporaryDirectory() as directory:
            temporary = Path(directory)
            shutil.copyfile(export / 'constants.npz', temporary / 'constants.npz')
            manifest = (export / 'manifest.json').read_bytes()
            (temporary / 'manifest.json').write_bytes(manifest.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
            crlf = build(temporary)[3]
        images.append({'model': case['model'], 'current_identity': current,
                       'partner_identity': case['identity'],
                       'crlf_manifest_reproduces_partner_identity': crlf == case['identity']})
    output = {'image_identity_audit': images, 'status': 'explained' if not any(r['matches']['unexplained'] for r in reports) and all(i['crlf_manifest_reproduces_partner_identity'] or i['current_identity'] == i['partner_identity'] for i in images) else 'unexplained_drift',
              'reports': reports,
              'limits': 'Line-ending classification only. Original byte hashes are unchanged. Existing synthesis/route guards still require exact bytes and do not accept this audit as checkpoint certification.'}
    print(json.dumps(output, indent=2))
    if output['status'] != 'explained':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
