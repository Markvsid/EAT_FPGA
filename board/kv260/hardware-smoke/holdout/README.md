# Full HAR board comparison

This harness checks the official 2,947-window HAR test partition for each
seed-17 mode. It reads all six logits per input, records FPGA counters and
host input-to-logits time, and compares classification to ground truth.
Each mode loads one model and reuses it for all windows. The preserved
software comparison supplies the expected logits.

On the host, prepare the data and verify the frozen vector anchor:

```sh
python -m model.data
python board/kv260/hardware-smoke/holdout/prepare_har.py --output kv260-har-holdout.zip
```

Use the [hardware setup](../README.md) and [matrix fixtures](../matrix/README.md).
On the board, put `run_har.py` beside the matrix runner and extract the
holdout archive into that directory's `holdout` subdirectory. Load the
[0420fff image](../../build-evidence/0420fff/README.md) and DMA buffer module.
Use the following commands on the board:

```sh
sudo python3 -u run_har.py --limit 10 --output pilot
sudo python3 -u run_har.py --output full-har
```

Each run writes per-frame JSONL files and a summary. Copy those files
to the host and compare them independently against the prepared fixture.

```sh
python board/kv260/hardware-smoke/holdout/summarize.py full-har holdout --clock-hz 99999999
```

The host interval is measured from input submission to logits readback.
Model load and preprocessing are outside this latency interval.
