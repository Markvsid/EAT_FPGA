# Windows report regression snapshot

Verified December 15, 2026, with Python 3.12 and GHDL 6.0.0 mcode.
The accelerator RTL and source manifest match group revision
`0420fff`. The test harness adds the inventory fix for worktrees
whose parent directory is named `build`.

- Structural GHDL analysis and elaboration passed 51 entities and 5 packages,
  including the implementation guard and the numeric boundary audit.
- All 14 selected functional suites passed. These include RTL primitives,
  intermediate reference traces, all three HAR modes, model loading, banks,
  register behavior and stream transactions.
- GHDL synthesis front-end tests passed 13 primitives and 8 integration tops.
- The Python suite passed 46 tests and 2 subtests after compiling the native
  integer reference kernel with Zig 0.15.2 for Windows. This host check does
  not measure KV260 Arm performance.

The [full hosted RTL run](https://github.com/Markvsid/EAT_FPGA/actions/runs/49214235727)
passed on the same accelerator RTL at `a30cfbc`. It also includes six
core workload/mode combinations, stress inputs and loaded-platform tests.
These checks establish RTL/software evidence and do not substitute for
the [physical board results](../../../board/kv260/build-evidence/0420fff/README.md).
