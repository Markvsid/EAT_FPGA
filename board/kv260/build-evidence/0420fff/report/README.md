# KV260 hardware measurements

The raw archive contains two experiments. Its SHA-256 is
`37bbbce3cbd7a7dc78d2e3a7be97ee12eefaaaebdd20855b9d8b7e9497a40a69`.

## Full HAR holdout on RTL source `0420fff`

Each seed-17 model processed all 2,947 official test windows. Independent
comparison against the frozen int32 reference found 53,046 exact logits across
8,841 inferences. Host timing starts with prepared inputs and ends at logits.

| Mode | Correct / total | Accuracy | Median kernel (ms) | Median host input-to-logits (ms) |
| --- | ---: | ---: | ---: | ---: |
| Quality | 2,755 / 2,947 | 93.48% | 284.016 | 285.001 |
| Balanced | 2,761 / 2,947 | 93.69% | 267.263 | 267.737 |
| Energy-Saver | 2,758 / 2,947 | 93.59% | 122.378 | 123.197 |

The [holdout harness](../../../hardware-smoke/holdout/) documents reproduction.
The [summary](har-holdout-summary.json) records p95s, counters and input hashes.

## SOM rail telemetry on archived build `395aaba`

Five windows of 20 inferences were measured for each HAR and Speech mode
using the archived demo image. The 600 inferences matched their fixture
references. The [summary](som-power-summary.json) integrates the onboard
INA260 U14 VCC_SOM readings across each window and divides by the number of
inferences. The measurement includes idle rail draw during each window.
Whole-board input energy requires external instrumentation.

```sh
tar -xzf report-board-0420fff.tar.gz
python summarize_som_power.py som-power-archived.jsonl
```

## Single-core Arm integer reference

The KV260's Cortex-A53 ran the same frozen model and prepared fixture as each
of the six FPGA smoke cases. The Python/NumPy integer encoder used the native
Arm C dot-product kernel, with CPU affinity and numerical-library threads
limited to one core. Each case used three warmups and five windows of ten
timed predictions. All 300 timed predictions matched all 6,150 reference
logits. Preprocessing and model construction are outside the timed interval.

| Workload and mode | Arm median (ms) | Arm p95 (ms) | FPGA smoke host median (ms) |
| --- | ---: | ---: | ---: |
| HAR Quality | 362.970 | 366.070 | 285.084 |
| HAR Balanced | 330.075 | 332.842 | 267.772 |
| HAR Energy-Saver | 158.766 | 161.272 | 123.242 |
| Speech Quality | 346.151 | 350.784 | 287.160 |
| Speech Balanced | 322.483 | 325.677 | 270.904 |
| Speech Energy-Saver | 156.494 | 157.427 | 125.363 |

The FPGA median uses three smoke passes on `0420fff`. The Arm p95 uses
50 repeats of one fixture per case. These data characterize the existing
single-core reference implementation and selected fixtures.

To reproduce, put the generated [matrix fixtures](../../../hardware-smoke/matrix/README.md)
in `~/eat-kv260-matrix`. Make a sibling working directory containing the
repository's `golden/` and `native/` packages, this directory's
`kv260-cpu-reference.py`, and the six seed-17 export directories under
`models/` with their original case names. In that working directory run
`python3 -m native.build`, then `python3 -u kv260-cpu-reference.py`.
The [raw timing log](arm-reference.log) and [summary](arm-reference-summary.json)
can be audited with `python summarize-kv260-cpu.py arm-reference.log ../smoke-results.json`.
