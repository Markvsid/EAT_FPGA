"""Repair the EAT_FPGA Windows checkout without changing numerical settings.

Run from the EAT_FPGA repository root with Python 3.12:
    py -3.12 -E .\fix_windows_synthesis.py
"""
import argparse
import datetime
import hashlib
from pathlib import Path
import re
import subprocess
import sys


def plan_repairs(root):
    package = root / 'rtl/pkg/eat_config_pkg.vhd'
    text = package.read_text(encoding='utf-8')
    changes = []
    for relative, label in [
        ('config/numerics.json', 'numeric SHA256'),
        ('rtl/config/rtl_candidate.json', 'RTL proposal SHA256'),
    ]:
        match = re.search(r'^-- ' + re.escape(label) + r': ([0-9a-f]{64})\s*$', text, re.M)
        if not match:
            raise ValueError(f'Cannot find the recorded {label}; no files changed')
        path = root / relative
        original = path.read_bytes()
        expected = match.group(1)
        if hashlib.sha256(original).hexdigest() == expected:
            continue
        normalized = original.replace(b'\r\n', b'\n')
        if hashlib.sha256(normalized).hexdigest() != expected:
            raise ValueError(f'{relative} differs beyond Windows line endings. '
                             'No files changed; send this output for review.')
        changes.append((path, original, normalized))

    checker = root / 'rtl/scripts/check_scaffold.py'
    original = checker.read_bytes()
    source = original.decode('utf-8')
    old = 'str(p.relative_to(ROOT))'
    new = 'p.relative_to(ROOT).as_posix()'
    if source.count(old) == 1:
        changes.append((checker, original, source.replace(old, new).encode('utf-8')))
    elif old in source or new not in source:
        raise ValueError('Unexpected check_scaffold.py version. No files changed; send its contents.')
    return changes


def apply_repairs(root, changes):
    if not changes:
        print('Windows compatibility repairs are already applied.')
        return None
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = root / 'rtl/build/windows_compat' / stamp
    # Retain every original before writing any repaired file.
    for path, original, replacement in changes:
        if path.read_bytes() != original:
            raise ValueError(f'{path} changed during repair; stop and retry.')
        saved = backup / path.relative_to(root)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(original)
    for path, original, replacement in changes:
        path.write_bytes(replacement)
        print('Repaired:', path.relative_to(root))
    print('Original files saved under:', backup)
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        changes = plan_repairs(root)
        apply_repairs(root, changes)
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f'STOP: {error}')
    print('Checking the complete implementation inventory...', flush=True)
    result = subprocess.run([
        sys.executable, '-E', str(root / 'rtl/scripts/check_scaffold.py'),
        '--require-implemented', 'eat_platform_wrapper',
    ], cwd=root, check=False)
    if result.returncode:
        raise SystemExit(result.returncode)
    print('WINDOWS_SYNTHESIS_CHECK_PASS')


if __name__ == '__main__':
    main()
