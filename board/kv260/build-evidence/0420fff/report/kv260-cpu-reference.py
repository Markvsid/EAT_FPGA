from pathlib import Path
import json
import os
import platform
import statistics
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
core = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {core})

import numpy as np
from golden.reference import IntegerEncoder

root = Path(__file__).resolve().parent
vectors_root = root.parent / "eat-kv260-matrix"
config = json.loads((vectors_root / "cases.json").read_text())
print("EAT_CPU_META " + json.dumps({
    "kernel": platform.release(), "machine": platform.machine(),
    "cpu_affinity": [core], "numpy": np.__version__, "threads": 1,
    "warmup_per_case": 3, "windows": 5, "inferences_per_window": 10,
    "window_gap_seconds": 1, "model_load_included": False,
    "native_compiler": json.loads((root / "native/build_metadata.json").read_text())["compiler"],
}), flush=True)
for case in config:
    encoder = IntegerEncoder(root / "models" / case, use_native=True)
    vector = vectors_root / case
    words = [int(line, 16) for line in (vector / "input.hex").read_text().splitlines()]
    raw = np.frombuffer(b"".join(word.to_bytes(8, "little") for word in words), dtype=np.int8)
    raw = raw.reshape(encoder.config["window_samples"], len(encoder.config["channels"]))
    expected = [
        int.from_bytes(int(line, 16).to_bytes(8, "little"), "little", signed=True)
        for line in (vector / "logits.hex").read_text().splitlines()
    ]
    for _ in range(3):
        if encoder.predict(raw).tolist() != expected:
            raise RuntimeError(f"{case}: CPU warmup did not match reference")
    windows = []
    for _ in range(5):
        time.sleep(1)
        values = []
        for _ in range(10):
            started = time.monotonic_ns()
            actual = encoder.predict(raw)
            stopped = time.monotonic_ns()
            if actual.tolist() != expected:
                raise RuntimeError(f"{case}: CPU logits differ from reference")
            values.append(stopped - started)
        windows.append(values)
    samples = sorted(ns for window in windows for ns in window)
    print("EAT_CPU_RESULT " + json.dumps({
        "case": case, "exact_logits_per_inference": len(expected),
        "latency_ns_by_window": windows,
        "median_ns": statistics.median(samples),
        "p95_ns": samples[(95 * len(samples) + 99) // 100 - 1],
    }), flush=True)
