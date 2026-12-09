"""Run isolated KV260 preflight/synthesis/routing with source and tool provenance.

Uses the installed Vivado, including vivado.bat on Windows. No board programming.
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PART = 'xck26-sfvc784-2LV-c'


def source_identity():
    paths = (ROOT / 'rtl/sources.f').read_text().splitlines() + [
        'rtl/sources.f', 'rtl/design_inventory.json', 'rtl/config/target_board.json',
        'rtl/constraints/core_clock_candidate.xdc', 'rtl/platform/vivado_ooc_candidate.tcl',
        'rtl/scripts/run_vivado.py', 'rtl/scripts/check_scaffold.py', 'requirements.lock',
    ]
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['preflight', 'synth', 'route'], default='preflight')
    parser.add_argument('--vivado', help='Path to vivado or vivado.bat if absent from PATH')
    parser.add_argument('--period-ns', type=float, default=5.0,
                        help='Start at the Word plan 200 MHz target; record a separate 6.667 ns fallback')
    parser.add_argument('--output', type=Path, help='New output directory (never overwrite a prior run)')
    args = parser.parse_args()
    if not math.isfinite(args.period_ns) or args.period_ns <= 0:
        parser.error('--period-ns must be finite and positive')
    executable = args.vivado or shutil.which('vivado') or shutil.which('vivado.bat')
    if not executable or not Path(executable).is_file():
        parser.error('Vivado not found. Use its configured shell or --vivado PATH_TO_VIVADO')
    executable = str(Path(executable).resolve())
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = (args.output or ROOT / 'rtl/build/vivado' / f'{stamp}_{args.stage}').resolve()
    output.mkdir(parents=True, exist_ok=False)
    def git(*arguments):
        return subprocess.check_output(['git', *arguments], cwd=ROOT, text=True).strip()
    before = source_identity()
    metadata = {
        'status': 'prepared', 'stage': args.stage, 'started_utc': stamp,
        'git_commit': git('rev-parse', 'HEAD'), 'git_status': git('status', '--short'),
        'source_sha256': before, 'platform': platform.platform(), 'python': sys.version,
        'python_executable': sys.executable, 'vivado_executable': executable, 'part': PART,
        'requested_period_ns': args.period_ns, 'requested_clock_hz': 1e9 / args.period_ns,
        'limits': 'Out-of-context only; no PS/DMA integration, bitstream, board timing or power.',
    }
    (output / 'working_tree.patch').write_bytes(subprocess.check_output(['git', 'diff', 'HEAD'], cwd=ROOT))
    for relative in git('ls-files', '--others', '--exclude-standard').splitlines():
        source = ROOT / relative
        if source.is_file():
            target = output / 'untracked_sources' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    preflight = output / 'preflight.tcl'
    preflight.write_text('''puts "Vivado: [version]"
set part xck26-sfvc784-2LV-c
set parts [get_parts -quiet $part]
puts "Matching target parts: $parts"
puts "Installed KV260 boards: [get_board_parts -quiet *kv260*]"
puts "Installed K26 boards: [get_board_parts -quiet *k26*]"
if {[llength $parts] != 1} {error "K26 device support is missing; add it using the Vivado installer"}
puts "EAT_KV260_PREFLIGHT_PASS"
''')
    tcl = preflight if args.stage == 'preflight' else ROOT / 'rtl/platform/vivado_ooc_candidate.tcl'
    command = [executable, '-mode', 'batch', '-notrace', '-log', str(output / 'vivado.log'),
               '-journal', str(output / 'vivado.jou'), '-source', str(tcl)]
    if args.stage != 'preflight':
        command += ['-tclargs', 'eat_platform_wrapper', PART, sys.executable]
        if args.stage == 'route':
            command.append('route')
    metadata['command'] = command
    env = dict(os.environ, EAT_VIVADO_OUTPUT_DIR=str(output),
               EAT_VIVADO_PERIOD_NS=str(args.period_ns))
    record = output / 'provenance.json'
    record.write_text(json.dumps(metadata, indent=2) + '\n')
    print(f'Run directory: {output}', flush=True)
    try:
        metadata['status'] = 'running'
        record.write_text(json.dumps(metadata, indent=2) + '\n')
        result = subprocess.run(command, cwd=output, env=env, check=False)
        metadata['returncode'] = result.returncode
        metadata['sources_unchanged'] = before == source_identity()
        # A zero exit code records command completion, not acceptable slack or fit.
        metadata['status'] = 'command_completed_review_reports' if result.returncode == 0 else 'failed'
        if not metadata['sources_unchanged']:
            metadata['status'] = 'invalid_sources_changed_during_run'
        if result.returncode or not metadata['sources_unchanged']:
            raise SystemExit(result.returncode or 1)
    except KeyboardInterrupt:
        metadata['status'] = 'interrupted'
        raise
    except OSError as error:
        metadata['status'] = 'failed_to_launch'
        metadata['error'] = str(error)
        raise
    finally:
        metadata['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        record.write_text(json.dumps(metadata, indent=2) + '\n')
        print(f'Keep the complete run folder: {output}', flush=True)


if __name__ == '__main__':
    main()
