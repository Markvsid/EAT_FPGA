# KV260 report evidence and outstanding measurements

This status tracks the requirements in the [completion checklist](completion_checklist.md)
and the [board measurement protocol](../host/measurement_protocol.md).

| Evidence | Verified result or remaining work |
| --- | --- |
| Software regression | 46 tests and 2 subtests passed on Windows with the compiled native integer reference kernel. |
| RTL regression | [The full CI job matrix](https://github.com/Markvsid/EAT_FPGA/actions/runs/49214235727) passed at `a30cfbc`. Git shows identical accelerator RTL and source manifest at the `0420fff` board build. A local GHDL rerun analyzed and elaborated 51 entities and 5 packages and passed all 14 functional suites. |
| Manuscript | The canonical manuscript passed its project audit and compiled with Tectonic 0.17.0. |
| Routed 100 MHz implementations | Archived image `395aaba` met timing. The [updated image](../board/kv260/build-evidence/0420fff/README.md) at `0420fff` also met timing, with +0.856 ns setup and +0.010 ns hold. |
| Physical smoke regression | Each image passed 18 on-board inferences across all three modes for HAR and Speech. Each matched 369 integer logits. The two revisions have separate results and cycle counts. |
| Full held-out board agreement | The complete HAR seed-17 run is underway on `0420fff`, using the official 2,947 windows per mode. Full Speech and additional seeds require further board runs. |
| Hardware latency | Kernel and host input-to-logits timing exist for the smoke cases. Sustained end-to-end measurements including preprocessing and a matched same-board Arm baseline remain open. |
| Energy and power | The KV260 INA260 monitors the SOM supply rail. The protocol calls for calibrated measurements at the whole-board input, which require a separate instrument. |
| Controlled board baselines and ablations | Separate dense/Arm comparisons and controlled precision, dropping, RTS, depth, nonlinear, and attention-dataflow experiments remain open. |
| Calibrated architectural model | The existing cycle estimates still fail the checklist's stated tolerance. Hardware cycle measurements provide reference points for recalibration. |

[AMD KV260 power specifications](https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Power-and-Electrical)
