"""Recover reports from a stopped PWL synthesis checkpoint; no synthesis or routing."""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from probe_vivado_block import PART, fingerprint, tcl_string
from route_vivado_block import digest, run_monitored, utc_now


def validate(root, source):
    evidence = json.loads((source / 'provenance.json').read_text())
    if (evidence.get('top') != 'eat_pwl_silu'
            or evidence.get('part') != PART
            or evidence.get('requested_period_ns') != 5.0
            or evidence.get('status') != 'stopped_for_low_memory'
            or evidence.get('sources_unchanged') is not True):
        raise ValueError('Expected the stopped, unchanged-source PWL 5 ns diagnostic')
    for key in ('source_sha256', 'flow_input_sha256'):
        recorded = evidence[key]
        current = fingerprint(root, recorded)
        drift = [name for name in recorded if current[name] != recorded[name]]
        if drift:
            raise ValueError('Inputs changed: ' + ', '.join(drift))
    checkpoint = source / 'synthesized.dcp'
    with ZipFile(checkpoint) as archive:
        metadata = ElementTree.fromstring(archive.read('dcp.xml'))
    expected = {'Top': 'eat_pwl_silu', 'Part': PART,
                'OutOfContext': '1', 'DisableAutoIOBuffers': '1'}
    actual = {key: metadata.find(key).get('Name')
              if metadata.find(key) is not None else None for key in expected}
    if actual != expected:
        raise ValueError('Unexpected checkpoint metadata: ' + repr(actual))
    # The original monitor stopped before recording a checkpoint hash. Record a
    # new intake hash, without pretending it was verified against an earlier hash.
    return evidence, checkpoint, actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vivado', required=True, type=Path)
    parser.add_argument('--synthesis-dir', required=True, type=Path)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    source = args.synthesis_dir.resolve()
    try:
        evidence, checkpoint, properties = validate(root, source)
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))
    vivado = args.vivado.resolve()
    if not vivado.is_file():
        parser.error('Vivado launcher does not exist')
    checkpoint_hash = digest(checkpoint)
    original_provenance_hash = digest(source / 'provenance.json')
    output = root / 'rtl/build/vivado_report_recovery' / (
        utc_now().strftime('%Y%m%dT%H%M%S%fZ') + '_eat_pwl_silu')
    output.mkdir(parents=True)
    tcl = output / 'reports.tcl'
    tcl.write_text(
        'if {[version -short] ne "2025.2" && ![string match "2025.2.*" [version -short]]} {error "Expected Vivado 2025.2 or a 2025.2.x update"}\n'
        f'open_checkpoint {tcl_string(checkpoint)}\n'
        f'set output {tcl_string(output)}\n'
        f'if {{[get_property PART [current_design]] ne {tcl_string(PART)}}} {{error "Wrong part"}}\n'
        '''set clocks [get_clocks -quiet]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "core_clk" || [get_property PERIOD $clocks] != 5.0} {
  error "Expected exactly one core_clk at 5 ns"
}
write_xdc -force [file join $output checkpoint_constraints.xdc]
report_utilization -hierarchical -file [file join $output synthesized_utilization.rpt]
report_ram_utilization -file [file join $output synthesized_ram.rpt]
report_utilization -file [file join $output device_utilization.rpt]
report_timing_summary -delay_type min_max -report_unconstrained -file [file join $output synthesized_timing.rpt]
report_timing -delay_type max -max_paths 10 -file [file join $output setup_paths.rpt]
puts "EAT_CHECKPOINT_REPORT_RECOVERY_COMPLETE"
''', encoding='utf-8')
    command = [str(vivado), '-mode', 'batch', '-notrace',
               '-log', str(output / 'vivado.log'),
               '-journal', str(output / 'vivado.jou'), '-source', str(tcl)]
    record = {
        'status': 'prepared', 'started_utc': utc_now().isoformat(),
        'top': evidence['top'], 'part': PART, 'requested_period_ns': 5.0,
        'synthesis_dir': str(source), 'checkpoint_properties': properties,
        'checkpoint_sha256_at_recovery_intake': checkpoint_hash,
        'checkpoint_hash_previously_recorded': False,
        'original_provenance_sha256': original_provenance_hash,
        'source_sha256': evidence['source_sha256'],
        'flow_input_sha256': evidence['flow_input_sha256'],
        'recovery_helper_sha256': digest(Path(__file__)),
        'report_tcl_sha256': digest(tcl), 'command': command,
        'timeout_minutes': 20,
        'scope': 'Report-only recovery of isolated OOC synthesis; no synthesis, route, bitstream or board action',
    }

    def unchanged():
        return (all(evidence[key] == fingerprint(root, evidence[key])
                    for key in ('source_sha256', 'flow_input_sha256'))
                and digest(checkpoint) == checkpoint_hash
                and digest(source / 'provenance.json') == original_provenance_hash)

    print('Report recovery folder:', output, flush=True)
    result = run_monitored(command, output, record, unchanged)
    if result == 0:
        required = ('checkpoint_constraints.xdc', 'synthesized_utilization.rpt',
                    'synthesized_ram.rpt', 'device_utilization.rpt',
                    'synthesized_timing.rpt', 'setup_paths.rpt')
        missing = [name for name in required if not (output / name).is_file()]
        if missing:
            result = 1
            record.update(status='failed_missing_artifacts', returncode=1,
                          missing_artifacts=missing)
        else:
            record['report_sha256'] = {name: digest(output / name) for name in required}
        (output / 'provenance.json').write_text(json.dumps(record, indent=2) + '\n')
    raise SystemExit(result)


if __name__ == '__main__':
    main()
