"""Synthesize production encoder memory slices without elaborating the core."""

import argparse
import json
from pathlib import Path
import re

from probe_vivado_block import PART, fingerprint, tcl_string
from route_vivado_block import digest, run_monitored, utc_now


GROUPS = {
    "raw": ("raw_mem",),
    "residual": ("x_mem", "y_mem"),
    "x": ("x_mem",),
    "y": ("y_mem",),
    "norm": ("n_mem",),
    "attention": ("att_mem",),
    "ffn": ("f_mem",),
    "qkv": ("qkv_mem",),
    "pool": ("pool_mem",),
}
SCALAR_STAGE = {
    "raw_mem": "stage=ST_EMBED",
    "x_mem": "stage=ST_SCORER",
    "n_mem": "matrix_stage(stage) and stage/=ST_EMBED and stage/=ST_PROJECTION "
             "and stage/=ST_FFN2 and stage/=ST_SCORER and stage/=ST_CLASSIFIER",
    "att_mem": "stage=ST_PROJECTION",
    "f_mem": "stage=ST_FFN2",
    "pool_mem": "stage=ST_CLASSIFIER",
}
STREAM_STAGE = {
    "x_mem": "stage/=ST_PWL and stage/=ST_POOL",
    "n_mem": "stage=ST_POOL",
    "f_mem": "stage=ST_PWL",
}
CORE = "rtl/top/eat_encoder_core.vhd"
PACKAGES = ["rtl/pkg/" + name + ".vhd" for name in
            ("eat_config_pkg", "eat_types_pkg", "eat_math_pkg", "eat_image_pkg")]


def extract(source, pattern):
    matches = re.findall(pattern, source, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f"Expected one production fragment for {pattern}, got {len(matches)}")
    return matches[0]


def memory_slice(source, group, top, measured_lane=None):
    names = GROUPS[group]
    declaration = extract(source, r"^  type banked_t is .+;")
    for name in names:
        geometry = extract(source, rf"^  signal [\w,]*\b{name}\b[\w,]* : (banked_t\(.+\));")
        declaration += f"\n  signal {name} : {geometry};"
    if any(name in STREAM_STAGE or name == "y_mem" for name in names):
        declaration += "\n" + extract(source, r"^  function read_beat\(.*?[\s\S]+?^  end;")
    if "n_mem" in names:
        declaration += "\n" + extract(source, r"^  function matrix_stage\(.*?[\s\S]+?end;")

    logic = []
    for name in names:
        # Extract assignment lines with the original address calculations.
        for line in source.splitlines():
            if line.strip().startswith(("if stage=", "elsif stage=")) and f"then {name}(lane," in line:
                predicate, assignment = line.strip().removesuffix(";").split(" then ", 1)
                stage = predicate.split(" ", 1)[1]
                logic.append(f"""if ({stage}) and t_mv='1' then
  for lane in 0 to C_LANES-1 loop
    if t_data.keep(lane)='1' then {assignment}; end if;
  end loop;
end if;""")
        for stage, line in re.findall(
            rf"^\s*when ([A-Z0-9_ |]+) =>\n\s*(if \w+_mv='1'.*? {name}\(lane,.*)$", source, re.MULTILINE
        ):
            logic.append(f"if {' or '.join('stage='+s.strip() for s in stage.split('|'))} then\n{line}\nend if;")
        if name == "raw_mem":
            line = extract(source, r"^\s*for lane in 0 to C_LANES-1 loop raw_mem\(lane,.+$")
            logic.append(f"""if raw_accept='1' and mem_rsp_i.error='0' and mem_rsp_i.tag=raw_word then
{line}
end if;""")
        if name in SCALAR_STAGE:
            line = extract(source, rf"data_value:={name}\(bank,word_address\);")
            lane_check = "" if measured_lane is None else f" and bank={measured_lane}"
            logic.append(f"""if t_accept='1' and ({SCALAR_STAGE[name]}) then
  address:=to_integer(t_q.address);bank:=address mod C_LANES;word_address:=address/C_LANES;
  if t_q.write_enable='0' and address<matrix_cmd.rows*matrix_cmd.reduction{lane_check} then
    {line}
    scalar_o<=std_logic_vector(resize(data_value,64));
  end if;
end if;""")
        if name in STREAM_STAGE:
            line = extract(source, rf"reader_a<=read_beat\({name},[^;]+;")
            logic.append(f"""if feed_a='1' and (reader_a_valid='0' or reader_a_ready='1') and ({STREAM_STAGE[name]}) then
  {line}
end if;""")
        if name == "y_mem":
            line = extract(source, r"reader_b<=read_beat\(y_mem,[^;]+;")
            logic.append(f"""if feed_b='1' and (reader_b_valid='0' or reader_b_ready='1') then
  {line}
end if;""")
        if name == "qkv_mem":
            address = extract(source, r"address:=to_integer\(a_q.address\);plane:=[^\n]+")
            read = extract(source, r"qkv_read_data<=qkv_mem\([^\n]+")
            lane_check = "" if measured_lane is None else f" and feature mod C_LANES={measured_lane}"
            logic.append(f"""if a_accept='1' and stage=ST_ATTENTION then
  {address}
  if plane<=2 and token<tokens and a_q.write_enable='0'{lane_check} then {read} end if;
end if;""")

    ports = {
        "clk_i, rst_i, running": "in std_logic",
        "stage": "in encoder_stage_t",
    }
    def add(port, declaration_type):
        ports[port] = declaration_type

    for producer in sorted(set(re.findall(r"\b([tanpfrmc])_mv='1'", "\n".join(logic)))):
        add(f"{producer}_mv", "in std_logic")
        add(f"{producer}_data", "in state_beat_t")
    if any(name in SCALAR_STAGE for name in names):
        add("t_accept", "in std_logic")
        add("t_q", "in mem_req_t")
        add("matrix_cmd", "in matrix_cmd_t")
        add("scalar_o", "out std_logic_vector(63 downto 0)")
    if "raw_mem" in names:
        add("raw_accept", "in std_logic")
        add("raw_word", "in natural range 0 to 319")
        add("mem_rsp_i", "in mem_rsp_t")
        add("profile_data", "in profile_t")
    if any(name in STREAM_STAGE or name in ("y_mem", "qkv_mem") for name in names):
        add("tokens", "in natural range 0 to C_MAX_TOKENS")
    for reader in ("a", "b"):
        if any(f"reader_{reader}<=read_beat" in statement for statement in logic):
            add("ctx", "in context_t")
            add(f"feed_{reader}, reader_{reader}_valid, reader_{reader}_ready", "in std_logic")
            add(f"read_{reader}_token", "in natural range 0 to C_MAX_TOKENS-1")
            add(f"read_{reader}_feature", "in natural range 0 to C_MAX_MATRIX_COLS-1")
            add(f"reader_{reader}", "out state_beat_t" if measured_lane is None else "out state_t")
    if "qkv_mem" in names:
        add("a_accept", "in std_logic")
        add("a_q", "in mem_req_t")
        add("qkv_read_data", "out state_t")

    interface = ";\n    ".join(f"{name} : {kind}" for name, kind in ports.items())
    operations = "\n".join(logic)
    if measured_lane is not None:
        # Only this physical lane is in scope. Keep every address and data bit
        # in that lane and expose its scalar and stream results independently.
        operations = operations.replace("for lane in 0 to C_LANES-1 loop",
                                        f"for lane in {measured_lane} to {measured_lane} loop")
        operations = re.sub(
            r"(reader_[ab])<=(read_beat\([^;]+);",
            lambda match: f"stream_value:={match[2]}; {match[1]}<=stream_value.data({measured_lane});",
            operations,
        )
    return f"""-- Generated from {CORE}. Scheduling controls are exposed as live inputs.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.eat_config_pkg.all;
use work.eat_types_pkg.all;
use work.eat_math_pkg.all;
use work.eat_image_pkg.all;
entity {top} is
  port (
    {interface}
  );
end entity;
architecture diagnostic of {top} is
{declaration}
begin
  process(clk_i)
    variable address, bank, word_address, plane, token, feature : natural;
    variable data_value : state_t;
    variable stream_value : state_beat_t;
  begin
    if rising_edge(clk_i) then
      if rst_i='0' and running='1' then
{operations}
      end if;
    end if;
  end process;
end architecture;
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vivado", type=Path, required=True)
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--runtime-optimized", action="store_true")
    parser.add_argument("--timeout-minutes", type=int, choices=range(1, 61), default=20, metavar="1..60")
    parser.add_argument("--lane", type=int, choices=range(8), metavar="0..7")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    hashes = fingerprint(root, [CORE, *PACKAGES, Path(__file__).name,
                                "probe_vivado_block.py", "route_vivado_block.py"])
    top = "eat_storage_" + args.group
    suffix = args.group if args.lane is None else f"{args.group}_lane{args.lane}"
    if args.lane is not None:
        top = "eat_storage_" + suffix
    source = memory_slice((root / CORE).read_text(), args.group, top, args.lane)
    output = root / "rtl/build/vivado_core_storage" / (utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_" + suffix)
    output.mkdir(parents=True)
    rtl = output / (top + ".vhd")
    rtl.write_text(source, encoding="ascii")
    clock = output / "clock.xdc"
    clock.write_text("create_clock -name core_clk -period 5.0 [get_ports clk_i]\n")
    tcl = output / "synthesize.tcl"
    reads = "\n".join(f"read_vhdl -vhdl2008 {tcl_string(path)}"
                      for path in [*(root / package for package in PACKAGES), rtl])
    directive = "RuntimeOptimized" if args.runtime_optimized else "default"
    tcl.write_text(f"""if {{[version -short] ne "2025.2" && ![string match "2025.2.*" [version -short]]}} {{error "Expected Vivado 2025.2 or a 2025.2.x update"}}
{reads}
read_xdc {tcl_string(clock)}
synth_design -mode out_of_context -top {top} -part {PART} -directive {directive}
write_checkpoint synthesized.dcp
report_utilization -hierarchical -file utilization.rpt
report_ram_utilization -file ram.rpt
report_timing_summary -report_unconstrained -file timing.rpt
""", encoding="ascii")
    command = [str(args.vivado.resolve()), "-mode", "batch", "-notrace", "-source", str(tcl)]
    record = {
        "status": "prepared", "started_utc": utc_now().isoformat(),
        "top": top, "part": PART, "requested_period_ns": 5.0,
        "source_sha256": hashes, "slice_sha256": digest(rtl),
        "clock_xdc_sha256": digest(clock), "synthesis_tcl_sha256": digest(tcl),
        "command": command, "timeout_minutes": args.timeout_minutes, "synthesis_directive": directive,
        "measured_lane": args.lane,
    }
    print("Core storage diagnostic:", output, flush=True)
    result = run_monitored(command, output, record, lambda: hashes == fingerprint(root, hashes))
    missing = [name for name in ("synthesized.dcp", "utilization.rpt", "ram.rpt", "timing.rpt")
               if not (output / name).is_file()]
    if result == 0 and missing:
        record.update(status="failed_missing_artifacts", returncode=1, missing_artifacts=missing)
        (output / "provenance.json").write_text(json.dumps(record, indent=2) + "\n")
        result = 1
    raise SystemExit(result)


if __name__ == "__main__":
    main()
