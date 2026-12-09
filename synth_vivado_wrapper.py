"""Run the integrated wrapper synthesis with a physical memory guard."""

import argparse
import json
import os
from pathlib import Path
import sys

from probe_vivado_block import PART, fingerprint, tcl_string
from route_vivado_block import digest, run_monitored, utc_now

DIAGNOSTIC_TOPS = (
    "eat_model_memory", "eat_input_buffer", "eat_rmsnorm", "eat_position_add",
    "eat_pwl_silu", "eat_encoder_core", "eat_attention_result_bank", "eat_encoder_lane_bank",
    "eat_mean_pool", "eat_constant_loader",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vivado", type=Path, required=True)
    parser.add_argument("--diagnostic-top", choices=DIAGNOSTIC_TOPS)
    parser.add_argument("--bank-words", type=int)
    parser.add_argument("--bank-wide", action="store_true")
    parser.add_argument("--synthesis-directive", choices=("default", "RuntimeOptimized"),
                        default="default", help="Vivado synthesis strategy; the default preserves the baseline flow")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    top = args.diagnostic_top or "eat_platform_wrapper"
    if top == "eat_encoder_lane_bank":
        if args.bank_words is None or args.bank_words < 1:
            parser.error("The lane-bank diagnostic requires a positive --bank-words")
    elif args.bank_words is not None or args.bank_wide:
        parser.error("Bank geometry options apply only to eat_encoder_lane_bank")
    manifest = root / "rtl/sources.f"
    flow = root / "rtl/platform/vivado_ooc_candidate.tcl"
    sources = [line.strip() for line in manifest.read_text().splitlines()
               if line.strip() and not line.lstrip().startswith("#")]
    hashes = fingerprint(root, sources)
    flow_inputs = fingerprint(root, [
        "rtl/sources.f", "rtl/platform/vivado_ooc_candidate.tcl",
        "rtl/constraints/core_clock_candidate.xdc", "rtl/scripts/check_scaffold.py",
        "rtl/design_inventory.json", "rtl/config/rtl_candidate.json", "config/numerics.json",
        "synth_vivado_wrapper.py", "route_vivado_block.py", "probe_vivado_block.py",
    ])
    stamp = utc_now().strftime("%Y%m%dT%H%M%S%fZ")
    if args.diagnostic_top:
        suffix = f"_{args.bank_words}_{'wide' if args.bank_wide else 'scalar'}" if args.bank_words else ""
        output = root / "rtl/build/vivado_memory_diagnostics" / f"{stamp}_{top}{suffix}"
    else:
        output = root / "rtl/build/vivado_wrapper" / f"{stamp}_synth"
    output.mkdir(parents=True)
    tcl = output / "synthesize.tcl"
    tcl.write_text(
        f'set argv [list {tcl_string(top)} {tcl_string(PART)} {tcl_string(sys.executable)}]\n'
        'set argc [llength $argv]\n'
        'if {[version -short] ne "2025.2" && ![string match "2025.2.*" [version -short]]} {error "Expected Vivado 2025.2 or a 2025.2.x update"}\n'
        f'source {tcl_string(flow)}\n'
        'report_utilization -file [file join $output device_utilization.rpt]\n'
        'puts "EAT_WRAPPER_SYNTHESIS_COMMAND_COMPLETE"\n',
        encoding="utf-8",
    )
    command = [
        str(args.vivado.resolve()), "-mode", "batch", "-notrace",
        "-log", str(output / "vivado.log"), "-journal", str(output / "vivado.jou"),
        "-source", str(tcl),
    ]
    record = {
        "status": "prepared",
        "started_utc": utc_now().isoformat(),
        "top": top,
        "part": PART,
        "requested_period_ns": 5.0,
        "synthesis_directive": args.synthesis_directive,
        "source_sha256": hashes,
        "flow_input_sha256": flow_inputs,
        "synthesis_tcl_sha256": digest(tcl),
        "command": command,
        "timeout_minutes": 20 if args.diagnostic_top else 60,
        "scope": "Default-generic RTL top OOC, no PS, AXI DMA IP, DDR/MIO or board constraints",
    }
    env = dict(os.environ, EAT_VIVADO_OUTPUT_DIR=str(output), EAT_VIVADO_PERIOD_NS="5.0",
               EAT_VIVADO_SYNTH_DIRECTIVE=args.synthesis_directive)
    if args.bank_words:
        wide = str(args.bank_wide).lower()
        env.update(EAT_VIVADO_BANK_WORDS=str(args.bank_words), EAT_VIVADO_BANK_WIDE=wide)
        record["vhdl_generics"] = {"G_WORDS": args.bank_words, "G_WIDE_READ": args.bank_wide}
    print("Synthesis folder:", output, flush=True)
    result = run_monitored(
        command, output, record,
        lambda: hashes == fingerprint(root, hashes) and flow_inputs == fingerprint(root, flow_inputs),
        env=env,
    )
    if result == 0:
        artifacts = ("synthesized.dcp", "synthesized_utilization.rpt", "synthesized_ram.rpt",
                     "synthesized_timing.rpt", "device_utilization.rpt", "core_clock_effective.xdc")
        missing = [name for name in artifacts if not (output / name).is_file()]
        if missing:
            record.update(status="failed_missing_artifacts", returncode=1, missing_artifacts=missing)
            result = 1
        else:
            clock = output / "clock.xdc"
            clock.write_bytes((output / "core_clock_effective.xdc").read_bytes())
            record["clock_xdc_sha256"] = digest(clock)
            record["checkpoint_sha256"] = digest(output / "synthesized.dcp")
        (output / "provenance.json").write_text(json.dumps(record, indent=2) + "\n")
    raise SystemExit(result)


if __name__ == "__main__":
    main()
