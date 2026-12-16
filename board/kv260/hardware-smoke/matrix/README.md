# KV260 hardware demo results

The archived 100 MHz EAT design passed three rounds of six seed-17 cases.
Every run reloaded and armed its model over AXI DMA. All 369 logits matched
the frozen integer reference exactly, and each case reproduced its cycle
count across all three rounds.

| Case | Bank | Exact logits per run | Kernel cycles | Kernel ms | Host input-to-logits median ms | Model load median ms |
| --- | --- | --- | --- | --- | --- | --- |
| har_quality_seed17 | 0 | 6 | 28303677 | 283.037 | 284.067 | 13.731 |
| har_balanced_seed17 | 1 | 6 | 26642426 | 266.424 | 266.757 | 11.383 |
| har_energy_saver_seed17 | 2 | 6 | 12198568 | 121.986 | 123.276 | 10.170 |
| speech_quality_seed17 | 0 | 35 | 28561404 | 285.614 | 286.226 | 13.733 |
| speech_balanced_seed17 | 1 | 35 | 26901861 | 269.019 | 269.953 | 11.375 |
| speech_energy_saver_seed17 | 2 | 35 | 12458331 | 124.583 | 125.436 | 10.168 |

Kernel time uses the observed clock of 99,999,999 Hz. The host interval
covers input DMA through output readback. It excludes model loading,
preprocessing, and presentation. Model load covers DMA transfers and arm.
These timings describe one vector per workload and mode. Full-dataset accuracy,
power and energy measurements, and comparative benchmarks remain pending.

## Reproduce

Use the [Linux setup](../README.md), including the archived bitstream,
overlay, and DMA buffer helper. From the repository root, with NumPy available:

```sh
python board/kv260/hardware-smoke/matrix/generate_cases.py matrix-fixtures
cp board/kv260/hardware-smoke/matrix/kv260_board_matrix.py matrix-fixtures/
```

The generator restores the CRLF manifest bytes used in the hardware run so
that image identities reproduce independently of Git checkout settings.

Copy that directory to the KV260 and place the compiled `eat_mmio.so` beside
the matrix script. Run `python3 kv260_board_matrix.py --check-fixture` and
`sudo python3 -u kv260_board_matrix.py`. For a short demo, add
`--case har_quality_seed17`.

[Run-level data and fixture hashes](board-results.json) ? [Summary CSV](summary.csv)
