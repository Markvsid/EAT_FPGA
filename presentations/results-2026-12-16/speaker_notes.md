## 1. EAT-FPGA Lite

Presentation for the project instructor and research group. Results through 16 December 2026. Lead with the full board tests, then explain scope and remaining evidence. No author identities have been assumed.

Sources (repository main da1fcca, retrieved 16 December 2026):


## 2. Project goal and input/output

The four-block encoder has width 128 and four attention heads. Modes change precision, token retention and exit depth. HAR uses 9 sensor channels over 128 samples, then 32 tokens. Speech classification uses prepared audio features and produces 35 class scores. This deck measures prepared inputs, not microphone capture or sensor acquisition. The implementation has host-selected finite modes rather than a learned runtime energy controller.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex

## 3. Full board tests now cover both workloads

Each case uses a separately exported seed-17 model. Both workloads use the newer routed 0420fff image. There are 8,841 HAR and 33,015 Speech inferences, totaling 41,856. The exact-input audit reports 53,046 HAR and 1,155,525 Speech logit comparisons, totaling 1,208,571. These are official test partitions previously observed during the project, not newly collected blind data. The full Speech same-input audit is a published summary; archived raw board outputs support independent review.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-same-input-full-audit.json

## 4. Accuracy depends on workload and mode

These are seed-17 physical board accuracies. HAR counts are 2755, 2761 and 2758 of 2947. Speech counts are 10170, 10030 and 10027 of 11005. Balanced exceeds Quality by six HAR windows and Energy-Saver by three windows, which is not a multi-seed superiority claim. Speech Energy-Saver falls 1.2994 percentage points below Quality. Earlier three-seed software means represent a different aggregate and must not be substituted for these board numbers.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 5. Energy-Saver cuts kernel time by 56–57%

Values are full-dataset median hardware cycle counts divided by the observed 99,999,999 Hz clock. HAR is 284.0156, 267.2627 and 122.3785 ms. Speech is 286.5986, 269.8538 and 124.9741 ms. Relative to Quality, Energy-Saver saves 56.91% HAR and 56.39% Speech kernel time, equivalent to about 2.32x and 2.29x. Balanced saves about 5.9%. Do not infer sustained application throughput from reciprocal kernel time.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 6. Measured latency starts with prepared inputs

Host input-to-logits includes DMA input, hardware execution and output readback, but excludes frontend preprocessing and loading the model. HAR host p95 is 285.1994 / 267.9280 / 123.2731 ms. Speech p95 is 287.3734 / 271.1210 / 125.4598 ms. The near-median p95 supports stable timing during these runs. The host-minus-kernel difference is an approximate comparison of separate median intervals, not a paired overhead estimator.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 7. Speech required an audit of the exact inputs

The frozen study comparison found 3250, 3210 and 3214 differing logits, respectively, on the same 93 clip indices per mode. Replaying those clips through IntegerEncoder(use_native=False) with the exact board int8 feature bytes yielded zero differences. A subsequent audit over every clip reports zero differences in all 1,155,525 logits. This supports correct FPGA arithmetic for the exact input tensors. The precise source of feature differences remains to be traced and archived. Do not describe the frozen comparison as exact or silently replace the old study record.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-replay-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-same-input-full-audit.json

## 8. SOM energy falls mainly because execution finishes sooner

These telemetry measurements use older archived build 395aaba, not newer 0420fff. INA260 U14 measures VCC_SOM, excluding portions of carrier-board input consumption. Each case has five windows of 20 repeated fixture inferences, totaling 600 predictions with exact outputs. Integrate sampled power over each window, divide by 20, then report the median of five windows. Idle rail draw is included. The mean measured power is about 3.18 W in all modes. Energy-Saver reduces median measured rail energy 56.69% HAR and 56.17% Speech versus Quality. This is not calibrated whole-board energy or full-dataset energy on the newer build.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/som-power-summary.json

## 9. FPGA fixture latency beats the single-core reference

The Cortex-A53 benchmark runs the Python/NumPy integer encoder using the native Arm C dot-product kernel. CPU affinity is one core and numerical-library threads are set to one. Three warmups precede five windows of ten predictions per case. All 300 predictions match all 6150 logits. FPGA values are host input-to-logits medians from three fixture runs on 0420fff. Ratios are CPU median / FPGA host median. This compares selected fixtures and an existing single-core reference, not optimized multicore NEON or a production inference library. CPU timing excludes preprocessing and model construction.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/arm-reference-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/kv260-cpu-reference.py

## 10. The newer full-system build meets 100 MHz timing

The physical full-dataset runs use source 0420fff, with Vivado 2025.2 and K26 part xck26-sfvc784-2LV-c. Routed setup WNS +0.856 ns and hold WHS +0.010 ns pass with zero failing endpoints. 129032 routable nets finish with no routing errors. The earlier 395aaba route has +0.317 ns setup. Newer OOC synthesis b5c6743 meets a 5 ns request with +0.016 ns setup, but that is not a routed 200 MHz result. Build 0420fff contains the newer accelerator RTL. Hold margin remains small.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/rtl/validation/kv260_wrapper_synthesis_2026_12_11_timing_met/README.md

## 11. What the results support

Accuracy and latency derive from all test examples in the official partitions at seed17. Observed numerical correctness is bounded to tested exports and inputs. The mode comparison changes several mechanisms together, so it cannot attribute gains independently to W4, dropping, RTS or early exit. HAR accuracy differences across modes are small and do not establish statistical superiority. Speech shows about 1.30 pp lower accuracy for the fastest mode. Energy evidence is narrower in build, input set and power boundary than latency evidence.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md

## 12. Remaining experiments for the paper

The controlling Word research plan, Section14 Paper1 and Section17, requires same-board controlled dense static W8A8 and Cortex-A53 baselines, ablations, a calibrated architectural model, and whole-board measurements. Full-test board testing for both workloads in seed17 is complete. Additional board seeds strengthen variability claims. Reconcile the frozen Speech frontend and preserve input hashes. Do not present the current single-core reference comparison as the final optimized CPU baseline.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/completion_checklist.md

## 13. Evidence and reproduction

The Git repository contains raw HAR and Speech board logs in compressed archives, summary JSON, bitstream hashes, timing reports, fixture generators and test harnesses. The presenter should use current main da1fcca for the data in this deck. The manuscript still contains stale timing statements in some sections, so the source evidence listed here governs this presentation. All chart values are literal values from these JSON summaries, and editable native chart data are embedded in the deck.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/README.md