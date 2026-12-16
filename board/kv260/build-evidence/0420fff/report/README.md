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
