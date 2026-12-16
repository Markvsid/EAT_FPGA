# KV260 routed build at 0420fff

Vivado 2025.2 built the 100 MHz PS, DMA, and accelerator design from group
source revision `0420fff`. The subsequent main changes through `8ab8b5c`
only affect the paper checks.

- Device: `xck26-sfvc784-2LV-c`.
- Setup slack: +0.856 ns. Hold slack: +0.010 ns. Zero failing endpoints.
- Routing: 129,032 of 129,032 routable nets completed, with zero routing errors.
- Exported PL clock: 99.999001 MHz. Accelerator and DMA AXI-Lite bases remain
  `0xA0000000` and `0xA0010000`.

| Artifact | SHA-256 |
| --- | --- |
| `eat_kv260.bit` | `51e1cc824b56d090d40df1ef51ea645e79bff10b664169c18516df8f332c92c2` |
| `eat_kv260.hwh` | `3105f6b19d1e1431a041d745063535f64635dd19ea3017e636ba7bdc17192a2a` |
| Bootgen Linux `eat_kv260.bit.bin` | `6eff6b1e6fd87c2fd68c3e1cf07952d5c2b8d5765c08a015615b4429aebd4209` |

Generate the Linux image with Vivado Bootgen 2025.2 and a BIF containing
`all: { eat_kv260.bit }`:

```sh
bootgen -arch zynqmp -image eat_kv260.bif -process_bitstream bin -w on
```

The Linux FPGA manager loaded this image in slot 0. The ABI and numeric
version read back as `0x00020000` and `0x00000002`. The first debugger probe
was followed by an unresponsive serial shell and the board was restarted.
After recovery, the normal Linux loading path completed three rounds of all
six smoke cases. All 369 logits matched the frozen integer reference.

| Case | Exact logits per run | Archived cycles | 0420fff cycles | 0420fff kernel ms | 0420fff host input-to-logits median ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| har_quality_seed17 | 6 | 28,303,677 | 28,402,017 | 284.020 | 285.084 |
| har_balanced_seed17 | 6 | 26,642,426 | 26,726,944 | 267.269 | 267.772 |
| har_energy_saver_seed17 | 6 | 12,198,568 | 12,238,526 | 122.385 | 123.242 |
| speech_quality_seed17 | 35 | 28,561,404 | 28,659,744 | 286.597 | 287.160 |
| speech_balanced_seed17 | 35 | 26,901,861 | 26,986,379 | 269.864 | 270.904 |
| speech_energy_saver_seed17 | 35 | 12,458,331 | 12,498,289 | 124.983 | 125.363 |

Both images ran at approximately 100 MHz. The cycle count was identical
across the three rounds of each case. The host interval covers input DMA
through output readback and excludes model loading. See the
[run-level results](smoke-results.json) and the
[archived-image regression](../../hardware-smoke/matrix/README.md).

The reports omit the build hostname and absolute workspace paths and
normalize trailing whitespace.
