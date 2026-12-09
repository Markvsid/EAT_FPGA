# December 8 KV260 follow-up evidence

- `vector_results.json` contains the captured regression data. All 30
  vector cases passed and the recorded source hashes matched the Windows
  worktree at handoff. Git normalizes VHDL line endings to LF. The report
  records the RMSNorm candidate with SHA-256
  `27b29fab0d30551cde4756e4b0d26b6acfb08bce2a26bf829b13e936c1057e94`.
  The same file with LF line endings has SHA-256
  `fe33bc58c39c263ac20551aa9d62ad5c65c281af4ae314d315f4f69caa47356b`.
- `rmsnorm_synthesized_*.rpt` came from Vivado 2025.2, run
  `20261208T214348841249Z_eat_rmsnorm`, targeting `xck26-sfvc784-2LV-c`
  out of context at 5 ns. The local machine identifier and workspace prefix
  were removed and archive line endings were normalized. The run reported
  −4.455 ns setup WNS, −5,472.906 ns TNS,
  1,646 failing setup endpoints and +0.050 ns hold slack. The checkpoint and
  complete provenance remain in the local build directory.

The combined encoder and loaded-platform passes in the December 3 archive
precede the RMSNorm candidate. Candidate combined regression, integrated
resource fit, routed timing and board validation remain open.
