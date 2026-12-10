# EAT KV260 bitstream at 100 MHz

Built on December 9, 2026 Central, with Vivado 2025.2 for the AMD Kria
KV260 (`xck26-sfvc784-2LV-c`). The build used the group's board-design
commit [`ed09653`](https://github.com/Markvsid/EAT_FPGA/commit/ed096532005e5520bd3c64df2db6fddcdb520e60)
and the accompanying `board-carrier-lookup.patch`.

The complete board design routed all 128,567 routable nets with zero routing
errors. Setup slack was +0.317 ns and hold slack was +0.010 ns, with zero
failing endpoints and zero DRC errors during bitstream generation. Board
programming and on-hardware inference are pending.

Use `eat_kv260.bit` for a temporary JTAG load in Vivado Hardware Manager.
The matching `eat_kv260.hwh` describes the hardware for PYNQ. The model
weights are loaded separately by the host.

| File | SHA-256 |
| --- | --- |
| `eat_kv260.bit` | `7d908ca0bcd8d67614997f8267b9b3b0cfefd07d9cd9399443ce870239f92943` |
| `eat_kv260.hwh` | `e84e7bd92a33cc93fe8fb613576f9d413ad3da16ff00464d79f711335dcbe45f` |
