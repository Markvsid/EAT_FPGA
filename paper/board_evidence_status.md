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
| Full held-out board agreement | On `0420fff`, all 2,947 official HAR test windows matched the reference exactly in each seed-17 mode, totaling 53,046 exact logits. See the [raw archive and timing summary](../board/kv260/build-evidence/0420fff/report/README.md). All 11,005 Speech test clips per mode matched a fresh reference for the exact int8 inputs, totaling 1,155,525 logits. The [Speech audit](../board/kv260/build-evidence/0420fff/report/speech/README.md) preserves differences against the frozen study. Additional seeds require further board runs. |
| Hardware latency | Kernel and host input-to-logits timing exist for both smoke matrices and the full HAR run. A [same-board single-core Arm reference](../board/kv260/build-evidence/0420fff/report/README.md#single-core-arm-integer-reference) passed 300 fixture predictions and recorded median and p95 across six cases. Full-dataset CPU timing and end-to-end timing including preprocessing remain open. |
| Energy and power | On archived image `395aaba`, 30 measurement windows captured the SOM supply rail during 600 fixture inferences with exact logits. The protocol calls for calibrated measurements at the whole-board input, which require a separate instrument. |
| Controlled board baselines and ablations | Separate dense/Arm comparisons and controlled precision, dropping, RTS, depth, nonlinear, and attention-dataflow experiments remain open. |
| Calibrated architectural model | The existing cycle estimates still fail the checklist's stated tolerance. Hardware cycle measurements provide reference points for recalibration. |

[AMD KV260 power specifications](https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Power-and-Electrical)
