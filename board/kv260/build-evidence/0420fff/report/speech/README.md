# Full Speech Commands v0.02 board run

Board build: `0420fff`, seed 17, 11,005 official test clips per mode.

| Mode | Board correct | Board accuracy | Frozen logit differences | Clips replayed | FPGA vs replay logit differences |
| --- | ---: | ---: | ---: | ---: | ---: |
| speech_quality_seed17 | 10170 | 92.41% | 3250 | 93 | 0 |
| speech_balanced_seed17 | 10030 | 91.14% | 3210 | 93 | 0 |
| speech_energy_saver_seed17 | 10027 | 91.11% | 3214 | 93 | 0 |

The board received checksummed prepared int8 features. Frozen logits are from the archived study. Each divergent clip was replayed using the exact feature bytes sent to the board and the NumPy integer reference. The replay comparison covers the divergent clips.

Raw archive SHA-256: cb7974e31706293260325d988e03c6f48512d9ca7252d67ac0ab9d60091c00a7

The archived demo overlay was restored and passed its six-logit check after the run.
