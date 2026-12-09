# KV260 Windows build evidence

This directory captures the Windows bring-up outputs associated with takeover
commit `328d64fe032616824f03c38c5d68f8046be793f0`. The archive includes Vivado
checkpoints, reports, logs, provenance and memory samples, along with simulation
results and generated test inputs. See the [takeover guide](../docs/handoffs/KV260_WINDOWS_NEXT_STEPS_2026-12-03.md)
for the current functional and timing status. Individual run provenance records
the source revision, tool options, limits and scope for that run. Some runs
stopped early or used older sources.

The snapshot excludes Vivado `.Xil` scratch directories, the machine's
`timing_closure_tools` installation, and `worktree_snapshots` containing local
recovery copies. Those directories remain on the original machine. Install
the required tools locally and check the exact source and checkpoint hashes
before reusing a checkpoint.
