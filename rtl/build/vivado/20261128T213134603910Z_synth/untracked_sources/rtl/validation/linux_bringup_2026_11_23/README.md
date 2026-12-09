# Linux toolchain bring-up snapshot

This is a partial snapshot, not a replacement for implementation_v2.

Python 3.12 and the locked dependencies are available. All 39 software tests
pass after preparing HAR and rebuilding the native CPU reference library.
GHDL 6 LLVM compiles, elaborates and runs the compiler smoke with matching
LLVM18 and GNAT13 runtimes. Structural checks analyze/elaborate 48 entities
and five packages; 27 frozen-export boundary audits pass.

Two complete core stress inferences also pass exactly: HAR Energy-Saver
minimum input (6 logits, 4,888,803 bench cycles) and Speech Energy-Saver
checkerboard (35 logits, 4,991,510 bench cycles). Their expected saturation
counts are 1,632 and 320. These are selected simulations, not full-dataset
accuracy or board measurements.

Only completed, fingerprint-checked reports are copied under reports/. The
remaining functional/synthesis-front-end checks and complete archived inference
coverage remain open at capture. Partial/interrupted simulations are not passes.
See status.json for scope, tool/source identities and remaining checks. Hosted
CI has not been rerun, and no Vivado or board result is claimed.

The laptop has Vivado 2025.2 and 32 GB RAM. Next external input is its installed
K26 support query, followed by actual synthesis. Commands and board readiness
stages are in ../../docs/KV260_LAPTOP_START.md.
