# KV260 hardware smoke-test results

On December 15, 2026, the KV260 ran the HAR Quality seed-17 reference vector
twice over the PS-to-PL AXI DMA path. The two recorded runs used bank 0 and
produced all six matching signed integer logits.

- Board design source: `ed09653` with the carrier board-file lookup patch.
- Archived Vivado 2025.2 build: `395aaba` on `windows/kv260-build-evidence`.
- Source bitstream SHA-256: `7d908ca0bcd8d67614997f8267b9b3b0cfefd07d9cd9399443ce870239f92943`.
- Bootgen Linux bitstream SHA-256: `18f2adcf2a76dc3113bc598d05257108f345c8df81fc148e8ee7214862d9e21e`.
- Ubuntu 22.04.4 LTS, AArch64 kernel `5.15.0-1027-xilinx-zynqmp`.
- Active Linux overlay: `eat-kv260`, slot 0. Linux reported `pl0_ref` at 99,999,999 Hz.
- Accelerator ABI and numeric version: `0x00020000` and `0x00000002`.
- Fixture ZIP SHA-256: `a053a0d061c1009eb3f527214b02ee512d4075400caf6b2618bab6a7170c8dae`.

The following lines are the recorded console results from
`eat-inference.log` and `eat-inference-repeat.log`, respectively.

```text
Model loaded and armed
PASS: 6 exact logits [-12257, -10602, -16288, 2821, 27439, -10878], 28303677 kernel cycles
```

```text
Model loaded and armed
PASS: 6 exact logits [-12257, -10602, -16288, 2821, 27439, -10878], 28303677 kernel cycles
```

The cycle counter covers kernel execution, about 283.04 ms at the reported
clock. The test covers one reference vector. Full-dataset accuracy,
end-to-end host latency and power measurements remain pending.

The matching Vivado reports are [routed timing](routed_timing.rpt),
[routed utilization](routed_utilization.rpt), and [route status](route_status.rpt).
The report headers omit the build hostname and absolute workspace path.
Report trailing whitespace has been normalized.

The [six-case regression](matrix/README.md) expands this result to all three
modes for both workloads, with run-level results for three rounds.
