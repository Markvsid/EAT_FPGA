"""Bounded, sequential implementation of a verified Vivado block checkpoint."""

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
import sys
from pathlib import Path
import subprocess
import time
from xml.etree import ElementTree
from zipfile import ZipFile

from probe_vivado_block import PART, fingerprint, stop_tree, tcl_string


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD),
        ("load", wintypes.DWORD),
        ("total", ctypes.c_ulonglong),
        ("available", ctypes.c_ulonglong),
        ("total_page", ctypes.c_ulonglong),
        ("available_page", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("available_virtual", ctypes.c_ulonglong),
        ("extended_virtual", ctypes.c_ulonglong),
    ]


def sample_memory():
    if sys.platform.startswith("linux"):
        fields = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            name, value = line.split(":", 1)
            fields[name] = int(value.split()[0])
        available, total = fields["MemAvailable"], fields["MemTotal"]
        return {"available_mib": available // 1024, "total_mib": total // 1024,
                "physical_load_percent": round(100 * (1 - available / total))}
    if os.name != "nt":
        raise OSError("Vivado memory monitoring requires Windows or Linux")
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed")
    return {
        "available_mib": status.available // 2**20,
        "total_mib": status.total // 2**20,
        "physical_load_percent": status.load,
    }


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vivado", type=Path, required=True)
    parser.add_argument("--synthesis-dir", type=Path, required=True)
    parser.add_argument("--timeout-minutes", type=int, default=20, choices=range(1, 61), metavar="1..60")
    args = parser.parse_args()

    root = Path.cwd().resolve()
    source = args.synthesis_dir.resolve()
    synthesis = json.loads((source / "provenance.json").read_text())
    hashes = synthesis["source_sha256"]
    current_hashes = fingerprint(root, hashes)
    drift = {name for name, value in hashes.items() if current_hashes[name] != value}
    top = synthesis["top"]
    checkpoint = source / "synthesized.dcp"
    if (
        synthesis["status"] != "command_completed_review_reports"
        or synthesis["part"] != PART
        or synthesis["requested_period_ns"] != 5.0
        or not synthesis["sources_unchanged"]
        or synthesis["clock_xdc_sha256"] != digest(source / "clock.xdc")
    ):
        parser.error("Synthesis provenance does not match the current inputs")
    if top not in ("eat_streaming_attention_engine", "eat_token_compactor", "eat_platform_wrapper"):
        parser.error("Unsupported checkpoint top")
    with ZipFile(checkpoint) as archive:
        metadata = ElementTree.fromstring(archive.read("dcp.xml"))
        if drift:
            # The manifest includes attention even for an OOC compactor run.
            # Reuse that checkpoint only for this one unrelated RTL change.
            if (
                top != "eat_token_compactor"
                or drift != {"rtl/attention/eat_streaming_attention_engine.vhd"}
                or b"eat_streaming_attention_engine" in archive.read(f"{top}.edf").lower()
            ):
                parser.error(f"Checkpoint inputs changed: {sorted(drift)}")
    expected = {"Top": top, "Part": PART, "OutOfContext": "1", "DisableAutoIOBuffers": "1"}
    checkpoint_properties = {key: metadata.find(key).get("Name") for key in expected}
    if checkpoint_properties != expected:
        parser.error(f"Unexpected checkpoint properties: {checkpoint_properties}")

    output = root / "rtl/build/vivado_isolated_route" / (utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_" + top)
    output.mkdir(parents=True)
    tcl = output / "route.tcl"
    tcl.write_text(
        f"set checkpoint {tcl_string(checkpoint)}\n"
        f"set output {tcl_string(output)}\n"
        + """open_checkpoint $checkpoint
puts "Opened design object: [current_design]"
set clocks [get_clocks -quiet]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "core_clk" || [get_property PERIOD $clocks] != 5.0} {
  error "Expected exactly one checkpoint clock, core_clk at 5 ns"
}
write_xdc -force [file join $output checkpoint_constraints.xdc]
set failed [catch {
  opt_design
  place_design
  phys_opt_design
  route_design
} reason]
if {$failed} {puts stderr "Implementation failed: $reason"}
if {$failed} {
  write_checkpoint -force [file join $output partial.dcp]
} else {
  write_checkpoint -force [file join $output routed.dcp]
}
set report_failed 0
foreach {name command} {
  route_status.rpt {report_route_status}
  utilization.rpt {report_utilization -hierarchical}
  timing.rpt {report_timing_summary -delay_type min_max -report_unconstrained}
  setup_paths.rpt {report_timing -delay_type max -max_paths 20}
  drc.rpt {report_drc}
  methodology.rpt {report_methodology}
} {
  if {[catch {{*}$command -file [file join $output $name]} report_error]} {
    puts stderr "$name failed: $report_error"
    set report_failed 1
  }
}
if {$failed} {error $reason}
if {$report_failed} {error "One or more reports failed"}
puts "EAT_ISOLATED_ROUTE_COMMAND_COMPLETE"
""",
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
        "synthesis_dir": str(source),
        "checkpoint_sha256": digest(checkpoint),
        "checkpoint_properties": checkpoint_properties,
        "clock_xdc_sha256": synthesis["clock_xdc_sha256"],
        "source_sha256": hashes,
        "current_source_sha256": current_hashes,
        "unrelated_manifest_drift": sorted(drift),
        "route_tcl_sha256": digest(tcl),
        "command": command,
        "timeout_minutes": args.timeout_minutes,
        "scope": "Isolated OOC, checkpoint core_clk at 5 ns, no board I/O timing or pin constraints added",
    }
    print("Implementation folder:", output, flush=True)
    raise SystemExit(run_monitored(command, output, record, lambda: current_hashes == fingerprint(root, hashes)))


def run_monitored(command, output, record, verify_sources, env=None):
    provenance = output / "provenance.json"
    threshold = 6 * 1024
    sample_interval = 1
    record.update(low_memory_stop_mib=threshold, consecutive_low_samples=1,
                  memory_sample_interval_seconds=sample_interval)
    result = 1
    record["status"] = "prepared"
    process = None
    minimum_available = None
    try:
        deadline = time.monotonic() + 60 * record["timeout_minutes"]
        with (output / "console.log").open("wb") as console, (output / "memory.jsonl").open("w") as memory:
            initial = sample_memory()
            minimum_available = initial["available_mib"]
            memory.write(json.dumps({"utc": utc_now().isoformat(), **initial}) + "\n")
            memory.flush()
            if minimum_available < threshold:
                record["status"] = "insufficient_memory_to_start"
                return result
            settings = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                        else {"start_new_session": True})
            process = subprocess.Popen(command, cwd=output, env=env, stdout=console,
                                       stderr=subprocess.STDOUT, **settings)
            record.update(status="running", launcher_pid=process.pid)
            provenance.write_text(json.dumps(record, indent=2) + "\n")
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    record["status"], result = "timed_out", 124
                    break
                try:
                    result = process.wait(timeout=min(sample_interval, remaining))
                    record["status"] = "command_completed_review_reports" if result == 0 else "failed"
                    break
                except subprocess.TimeoutExpired:
                    current = sample_memory()
                    memory.write(json.dumps({"utc": utc_now().isoformat(), **current}) + "\n")
                    memory.flush()
                    minimum_available = min(minimum_available, current["available_mib"])
                    if current["available_mib"] < threshold:
                        record["status"] = "stopped_for_low_memory"
                        break
    except KeyboardInterrupt:
        record["status"], result = "interrupted", 130
    except OSError as error:
        record.update(status="execution_error", error=str(error))
    finally:
        try:
            if process is not None and process.poll() is None:
                stop_tree(process)
        finally:
            record["minimum_available_physical_mib"] = minimum_available
            record["finished_utc"] = utc_now().isoformat()
            record["sources_unchanged"] = verify_sources()
            if not record["sources_unchanged"]:
                record["status"], result = "invalid_sources_changed", 1
            record["returncode"] = result
            provenance.write_text(json.dumps(record, indent=2) + "\n")
            print("Vivado status:", record["status"], flush=True)
    return result


if __name__ == "__main__":
    main()
