## 1. EAT-FPGA Lite

Introduce the project as a study of how to run a compact artificial-intelligence model on reconfigurable hardware with less work per prediction. Results are through 16 December 2026. This introductory deck uses the same numerical evidence as the earlier results presentation.

Sources (repository main da1fcca, retrieved 16 December 2026):


## 2. Why run AI on a small device?

Motivation, not a measured result. A system near a sensor may need to make predictions locally. Inference is the use of an already trained model to make a prediction. Computational cost, response time and energy can constrain a device. This study asks whether a restricted set of cheaper execution modes preserves useful classification quality. Do not imply that the project demonstrated network independence, a battery-life gain, or a live wearable application.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex

## 3. The two tasks we tested

Activity recognition uses UCI HAR smartphone inertial sensor records: nine channels over 128 time samples, with six labels. The six classes are walking, walking upstairs, walking downstairs, sitting, standing and laying as named in the dataset. Speech Commands v0.02 provides 35 named-word classes. The host prepares numerical features from recordings. These are recorded benchmark tasks, not a demonstration using live sensor or microphone capture.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex

## 4. What the Transformer does

Explain a Transformer encoder without assuming knowledge of attention. Small numerical chunks are tokens. Attention mixes information between chunks according to learned relationships. Four attention heads are parallel learned views within a block, but this detail is optional for delivery. The model applies attention and feed-forward processing in a stack of blocks, then pools the sequence into a classifier. Scores are fixed-point integers in this implementation, not probabilities. Training learns weights locally from scratch.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex

## 5. Where the FPGA fits

FPGA means field-programmable gate array. It is a reconfigurable digital chip. VHDL describes the hardware execution units. The target is AMD SK-KV260-G with a K26 device and an Arm processing system. Training occurs on a computer, while inference runs through custom programmable logic. Linux on the Arm CPU loads weights, sends prepared input through AXI DMA and reads scores. The accelerator does not train the model on the board. This project uses a common RTL engine with separately exported mode models for the reported tests.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/README.md

## 6. Three modes change how much work the model does

A weight is a learned numerical model parameter. Fewer bits allow less precise values. All modes begin with 32 tokens and eight-bit projection activations. Quality uses eight-bit projection weights and all four blocks. Balanced uses four-bit weights and 26 later tokens, including two summaries, across four blocks. Energy-Saver uses four-bit weights and 20 later tokens, including four summaries, and exits after block two. Reduction follows the first block. Discarded chronological groups of four become weighted summaries rather than disappearing without representation. The host chooses the mode. There is no learned energy-budget controller in this Lite implementation. Mode names do not guarantee accuracy ranking or lower measured watts.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex

## 7. How we tested the system

Models train locally from scratch rather than using a downloaded pretrained backbone. Validation selects checkpoints. HAR splits are participant-disjoint and Speech splits are speaker-disjoint. Earlier software training reports three initialization seeds, but full-dataset board measurements here use seed17 only. The official test partitions were previously observed during the project, so do not call them newly collected blind validation. There are 8841 HAR and 33015 Speech board inferences, totaling 41856. The CPU reference is an independently implemented integer encoder, separate from the FPGA implementation.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/EAT_FPGA_Lite.tex
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 8. The FPGA correctly classifies most test examples

Accuracy is the fraction of examples whose highest-scoring class matches the dataset label. It differs from exact arithmetic agreement with the reference. Activity counts are 2755,2761,2758 of 2947 and Speech counts are 10170,10030,10027 of 11005. Mode differences in HAR are small: Balanced exceeds Quality by six windows. The results do not establish a general accuracy ranking across initialization seeds. Speech Energy-Saver is 1.2994 percentage points below Quality.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 9. Energy-Saver makes predictions about 2.3× faster

The graph uses full-dataset median kernel times. Kernel means the interval of accelerator computation, excluding model loading, input transfer and preprocessing. Each time comes from cycles divided by the observed 99,999,999 Hz clock. Activity times are 284.0156,267.2627,122.3785 ms. Speech times are 286.5986,269.8538,124.9741 ms. Energy-Saver saves 56.91% and 56.39%, with speedups 2.3208 and 2.2933. Balanced saves about 6%. A millisecond is one thousandth of a second. Avoid claiming end-to-end application throughput from reciprocal compute latency.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 10. Correct hardware can still make a wrong prediction

Separate task accuracy from hardware correctness. A model can misclassify an example and the hardware can reproduce the model exactly. Exact score comparisons are stronger than agreeing only on the selected class. Activity recognition has 53,046 exact class scores. The full speech audit reports 1,155,525 exact class scores for the same input bytes. Comparison with older frozen speech outputs differed on 93 clips per mode, with 3,250 / 3,210 / 3,214 differing scores. Replaying the actual board inputs gave zero differences. The full audit then reports the same agreement over every clip. The precise upstream preprocessing cause still needs documentation. Preserve frozen study provenance.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-same-input-full-audit.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-replay-summary.json

## 11. Lower computation time reduces measured energy

Power is energy consumed per unit time, measured in watts. Energy per prediction is power integrated over an inference interval, measured here in millijoules. The onboard INA260 U14 observes VCC_SOM, covering the system-on-module rather than the entire carrier board input. Five windows of 20 inferences per case total 600 fixture predictions. Mean rail power stays near 3.18 W across modes. Median Energy-Saver rail energy drops 56.69% for activity and 56.17% for speech versus Quality. Idle rail draw is included. These measurements use the older 395aaba build, whereas full accuracy and latency use 0420fff. They do not define a measured accuracy versus energy curve for one build. External instrumentation is needed for calibrated whole-board input energy.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/som-power-summary.json

## 12. The FPGA is faster than our CPU reference

The comparison uses the Cortex-A53 CPU on the same board, with one core and one numerical-library thread. Python/NumPy calls a native Arm C dot-product kernel. Each case uses three warmups and 50 timed predictions. All 300 predictions match all 6,150 class scores. FPGA times are medians from three saved-example runs on 0420fff, including input transfer through output readback. Both sides exclude model setup and preprocessing. CPU time divided by FPGA time ranges from 1.1904 to 1.2882. Optimized multicore or SIMD inference could change this result.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/arm-reference-summary.json

## 13. What we have demonstrated

Claims apply to the seed-17 exported models and the prepared inputs tested. Accuracy and full-test latency use build 0420fff at 100 MHz. Power measurements use build 395aaba and repeated examples at the VCC_SOM supply boundary. Mode comparisons change several mechanisms together, so their individual contributions remain unknown. Lower energy mainly follows shorter execution. Whole-board battery-life improvement has not been measured.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md

## 14. What remains before the paper’s main claim

The controlling Word research plan, Paper 1 in Section 14 and the Section 17 checklist, requires calibrated whole-board measurements, a separately built dense static W8A8 baseline, a CPU comparison, controlled experiments for each mechanism, and a calibrated cycle model. A controlled ablation changes one mechanism at a time to measure its contribution. Full-test board correctness is complete for both workloads at seed 17. Additional training initializations would show how stable the accuracy tradeoffs are. The team must trace and document the speech input-preparation difference.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md

## 15. Appendix: measured speed and hardware timing

100 MHz means approximately 100 million clock ticks per second. Routed timing checks the delays after hardware placement and wiring. Build 0420fff has setup slack of +0.856 ns and hold slack of +0.010 ns, zero failing endpoints, and all 129,032 routable nets completed without errors. Positive slack means the reported timing requirement passes. Out-of-context synthesis at b5c6743 meets a 5 ns request with +0.016 ns setup slack. This is an estimate before full-system routing, not a measured 200 MHz operating point.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/rtl/validation/kv260_wrapper_synthesis_2026_12_11_timing_met/README.md

## 16. Appendix: timing includes data transfer

Host input-to-logits time starts with transferring prepared inputs and ends with reading the class scores. It excludes loading model parameters, sensor acquisition, speech feature extraction and presentation. The median is the middle observation. The 95th percentile is the time within which 95% of the recorded predictions finish. Close median and 95th-percentile times indicate consistent timing during these runs, not a guarantee for every operating environment.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/har-holdout-summary.json
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/speech-holdout-summary.json

## 17. Appendix: source evidence

All measured results come from repository main at da1fcca. Citations in each slide’s notes link to that revision. Compressed archives under board/kv260/build-evidence/0420fff/report contain the raw activity and speech board logs. A published audit summary records the full speech comparison using the exact board inputs. Earlier frozen outputs remain available for comparison. The Word research plan controls the scientific scope.

Sources (repository main da1fcca, retrieved 16 December 2026):
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/paper/board_evidence_status.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/report/speech/README.md
https://github.com/Markvsid/EAT_FPGA/blob/da1fcca/board/kv260/build-evidence/0420fff/README.md