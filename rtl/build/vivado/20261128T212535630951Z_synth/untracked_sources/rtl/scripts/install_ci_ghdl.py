"""Install checksum-pinned GHDL 6 on Linux x86_64 and exercise its compiler.

Ubuntu 24.04 LLVM prerequisite: libllvm18, libgnat-13, zlib1g and gcc.
Both backends are standalone distributions; no guessed /usr/bin backend paths.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKSUMS = {
    'mcode': '30d6a977b8456d140bbafecbbe64b1947a3d92eeae8f5e6d9f528a174f9566e7',
    'llvm': 'e0064cd3d1569e7fca27b186b0d71e80c087de90db4e466ed77dc669a574d8bc',
}
SMOKE = '''library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
entity eat_toolchain_smoke is end;
architecture test of eat_toolchain_smoke is
  signal count : unsigned(3 downto 0) := (others => '0');
begin
  process
  begin
    for i in 1 to 7 loop
      count <= count + 1;
      wait for 1 ns;
    end loop;
    assert count = 7 report "arithmetic smoke failed" severity failure;
    report "EAT_TOOLCHAIN_SMOKE_PASS";
    std.env.finish;
    wait;
  end process;
end;
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', choices=CHECKSUMS, required=True)
    args = parser.parse_args()
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'):
        parser.error('These pinned distributions require Linux x86_64')
    name = f'ghdl-{args.backend}-6.0.0-ubuntu24.04-x86_64'
    tools = ROOT / '.tools/ghdl'
    tools.mkdir(parents=True, exist_ok=True)
    archive = tools / (name + '.tar.gz')
    url = f'https://github.com/ghdl/ghdl/releases/download/v6.0.0/{archive.name}'
    if not archive.exists():
        partial = archive.with_suffix('.download')
        with urllib.request.urlopen(url, timeout=120) as response, partial.open('wb') as output:
            shutil.copyfileobj(response, output)
        partial.replace(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != CHECKSUMS[args.backend]:
        raise SystemExit(f'GHDL archive checksum mismatch: {archive}')
    with tarfile.open(archive) as package:
        package.extractall(tools, filter='data')
    ghdl = tools / name / 'bin/ghdl'
    report_dir = ROOT / 'rtl/build/toolchain'
    report_dir.mkdir(parents=True, exist_ok=True)
    log_path = report_dir / (args.backend + '.log')
    record = {'status': 'failed', 'backend': args.backend, 'url': url,
              'sha256': digest, 'executable': str(ghdl), 'platform': platform.platform()}
    try:
        with log_path.open('w') as log, tempfile.TemporaryDirectory(prefix='eat-ghdl-') as work:
            def run(command):
                log.write('$ ' + ' '.join(map(str, command)) + '\n')
                log.flush()
                result = subprocess.run(list(map(str, command)), cwd=work, text=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
                log.write(result.stdout)
                log.flush()
                print(result.stdout, end='', flush=True)
                result.check_returncode()
                return result.stdout
            record['version'] = run([ghdl, '--version'])
            for executable in [ghdl, *([ghdl.parent / 'ghdl1-llvm'] if args.backend == 'llvm' else [])]:
                dependencies = run(['ldd', executable])
                if 'not found' in dependencies:
                    raise RuntimeError(f'Missing runtime library for {executable}; see {log_path}')
            source = Path(work) / 'smoke.vhd'
            source.write_text(SMOKE)
            run([ghdl, '-a', '--std=08', source])
            run([ghdl, '-e', '--std=08', 'eat_toolchain_smoke'])
            output = run([ghdl, '-r', '--std=08', 'eat_toolchain_smoke', '--assert-level=error'])
            if 'EAT_TOOLCHAIN_SMOKE_PASS' not in output:
                raise RuntimeError('Smoke simulation did not complete')
            record['status'] = 'passed'
    finally:
        (report_dir / (args.backend + '.json')).write_text(json.dumps(record, indent=2) + '\n')
    if os.environ.get('GITHUB_PATH'):
        with open(os.environ['GITHUB_PATH'], 'a') as output:
            output.write(str(ghdl.parent) + '\n')
    print(f'GHDL compiler smoke passed. Add to PATH: {ghdl.parent}')


if __name__ == '__main__':
    main()
