"""Synthesize ONE EAT_FPGA block for memory-mapping diagnosis, without RTL edits.

Run from the EAT_FPGA root with Python 3.12. Default: attention block, 5 ns,
15-minute time limit. Completion does not establish whole-design fit or timing.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys

TOPS = ('eat_streaming_attention_engine', 'eat_token_compactor', 'eat_rmsnorm',
        'eat_position_add', 'eat_pwl_silu', 'eat_input_buffer')
PART = 'xck26-sfvc784-2LV-c'


def tcl_string(value):
    text = str(value).replace('\\', '/')
    for character in ('"', '$', '[', ']'):
        text = text.replace(character, '\\' + character)
    return '"' + text + '"'


def fingerprint(root, sources):
    return {s: hashlib.sha256((root / s).read_bytes()).hexdigest() for s in sources}


def stop_tree(process):
    """Terminate only the process tree launched by this diagnostic."""
    if process.poll() is not None:
        return
    if os.name == 'nt':
        result = subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=30, check=False)
        print(result.stdout, end='', flush=True)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name != 'nt':
            os.killpg(process.pid, signal.SIGKILL)
        else:
            raise RuntimeError('Diagnostic did not stop. End only its Vivado process in Task Manager.')
        process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--top', choices=TOPS, default=TOPS[0])
    parser.add_argument('--vivado', required=True, help='Full path to vivado.bat on Windows')
    parser.add_argument('--timeout-minutes', type=float, default=15)
    args = parser.parse_args()
    if not 0 < args.timeout_minutes <= 60:
        parser.error('Timeout must be between 0 and 60 minutes')
    executable = shutil.which(args.vivado) or args.vivado
    if not Path(executable).is_file():
        parser.error('Vivado launcher does not exist at the supplied path')
    root = Path.cwd().resolve()
    manifest = root / 'rtl/sources.f'
    checker = root / 'rtl/scripts/check_scaffold.py'
    if not manifest.is_file() or not checker.is_file():
        parser.error('Run this command from the EAT_FPGA repository root')
    sources = [s.strip() for s in manifest.read_text().splitlines()
               if s.strip() and not s.lstrip().startswith('#')]
    before = fingerprint(root, sources)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = root / 'rtl/build/vivado_diagnostics' / (stamp + '_' + args.top)
    output.mkdir(parents=True, exist_ok=False)
    (output / 'clock.xdc').write_text('create_clock -name core_clk -period 5.0 [get_ports clk_i]\n')
    tcl = output / 'probe.tcl'
    tcl.write_text('''# Isolated block diagnostic. No board programming or RTL edits.
set root ROOT_VALUE
set output OUTPUT_VALUE
set top TOP_VALUE
set part xck26-sfvc784-2LV-c
set python PYTHON_VALUE
if {[llength [get_parts -quiet $part]] != 1} {error "Target part is not installed"}
if {[catch {exec $python -E [file join $root rtl/scripts/check_scaffold.py] --require-implemented $top} reason]} {
  error "Implementation gate failed: $reason"
}
puts $reason
set metadata [open [file join $output run_metadata.txt] w]
puts $metadata "Vivado: [version -short]"
puts $metadata "Part: $part; isolated top: $top; requested period: 5 ns"
puts $metadata "Diagnostic only: no full-platform fit, routing, bitstream or board result"
close $metadata
set manifest [open [file join $root rtl/sources.f] r]
set sources [split [read $manifest] "\\n"]
close $manifest
foreach source $sources {
  set source [string trim $source]
  if {$source eq "" || [string index $source 0] eq "#"} {continue}
  read_vhdl -vhdl2008 [file join $root $source]
}
read_xdc [file join $output clock.xdc]
synth_design -mode out_of_context -top $top -part $part
report_utilization -hierarchical -file [file join $output utilization.rpt]
if {[llength [info commands report_ram_utilization]]} {
  report_ram_utilization -file [file join $output ram.rpt]
}
write_checkpoint -force [file join $output synthesized.dcp]
report_timing_summary -report_unconstrained -file [file join $output timing.rpt]
puts "EAT_BLOCK_PROBE_COMMAND_COMPLETE: review resource and memory reports"
'''.replace('ROOT_VALUE', tcl_string(root))
        .replace('OUTPUT_VALUE', tcl_string(output))
        .replace('TOP_VALUE', tcl_string(args.top))
        .replace('PYTHON_VALUE', tcl_string(sys.executable)))
    command = [str(Path(executable).resolve()), '-mode', 'batch', '-notrace',
               '-log', str(output / 'vivado.log'), '-journal', str(output / 'vivado.jou'),
               '-source', str(tcl)]
    def git(*arguments):
        result = subprocess.run(['git', *arguments], cwd=root, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        return result.stdout.strip() if result.returncode == 0 else None
    record = {'status': 'prepared', 'started_utc': stamp, 'top': args.top, 'part': PART,
              'requested_period_ns': 5.0, 'timeout_minutes': args.timeout_minutes,
              'git_commit': git('rev-parse', 'HEAD'), 'git_status': git('status', '--short'),
              'python': sys.version, 'platform': platform.platform(),
              'source_sha256': before, 'command': command,
              'probe_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'probe_tcl_sha256': hashlib.sha256(tcl.read_bytes()).hexdigest(),
              'clock_xdc_sha256': hashlib.sha256((output / 'clock.xdc').read_bytes()).hexdigest(),
              'limits': 'One-block OOC diagnostic, not a complete platform or validated RTL repair.'}
    metadata = output / 'provenance.json'
    def save():
        metadata.write_text(json.dumps(record, indent=2) + '\n')
    save()
    print('Diagnostic folder:', output, flush=True)
    print(f'One block only: {args.top}. Time limit: {args.timeout_minutes:g} minutes.', flush=True)
    process = None
    code = 1
    try:
        settings = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
                    else {'start_new_session': True})
        process = subprocess.Popen(command, cwd=output, **settings)
        record['launcher_pid'] = process.pid
        record['status'] = 'running'
        save()
        code = process.wait(timeout=args.timeout_minutes * 60)
        record['returncode'] = code
        record['status'] = 'command_completed_review_reports' if code == 0 else 'failed'
        if code == 0 and not all((output / p).is_file() for p in ['utilization.rpt', 'synthesized.dcp']):
            record['status'] = 'failed_missing_reports'
            code = 1
    except subprocess.TimeoutExpired:
        record['status'] = 'timed_out_not_passed'
        code = 124
        print('Time limit reached. Stopping only this diagnostic process tree.', flush=True)
        stop_tree(process)
    except KeyboardInterrupt:
        record['status'] = 'interrupted_not_passed'
        code = 130
        if process is not None:
            stop_tree(process)
    except OSError as error:
        record['status'] = 'failed_to_launch'
        record['error'] = str(error)
        print('Launch failed:', error, flush=True)
    finally:
        record['sources_unchanged'] = before == fingerprint(root, sources)
        if not record['sources_unchanged']:
            record['status'] = 'invalid_sources_changed'
            code = 1
        record['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save()
        print('Diagnostic status:', record['status'], flush=True)
        print('Keep:', output, flush=True)
    raise SystemExit(code)


if __name__ == '__main__':
    main()
