"""Replay recorded Speech discrepancies with the exact int8 input bytes."""
import json
from pathlib import Path
import sys

import numpy as np

from golden.reference import IntegerEncoder

fixture, results, study = map(Path, sys.argv[1:])
metadata = json.loads((fixture / "holdout.json").read_text())
reports = []
for case, spec in metadata["cases"].items():
    path = results / f"{case}.jsonl"
    inputs = np.fromfile(fixture / spec["input"], dtype=np.int8).reshape(-1, 64, 40)
    frozen = np.fromfile(fixture / spec["expected"], dtype="<i4").reshape(-1, 35)
    export = study / "results/alignment_study/exports" / case
    cpu = None
    discrepancies = []
    with path.open() as records:
        for line in records:
            row = json.loads(line)
            index = row["index"]
            board = np.asarray(row["logits"], dtype=np.int32)
            count = int(np.count_nonzero(board != frozen[index]))
            if count != row["mismatching_logits"]:
                raise ValueError(f"{case} frame {index}: recorded comparison count differs")
            if count:
                if cpu is None:
                    cpu = IntegerEncoder(export, use_native=False)
                replay = cpu.predict(inputs[index])
                discrepancies.append({
                    "frame": index,
                    "board_vs_frozen": count,
                    "replay_vs_frozen": int(np.count_nonzero(replay != frozen[index])),
                    "board_vs_replay": int(np.count_nonzero(board != replay)),
                })
    reports.append({
        "case": case,
        "frames_with_frozen_disagreement": len(discrepancies),
        "mismatching_logits_vs_exact_input_replay": sum(x["board_vs_replay"] for x in discrepancies),
        "replayed_frames": discrepancies,
    })
print(json.dumps(reports, indent=2))
