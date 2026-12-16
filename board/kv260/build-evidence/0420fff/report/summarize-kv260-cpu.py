import argparse
import json
from pathlib import Path
import statistics

parser = argparse.ArgumentParser()
parser.add_argument("log", type=Path)
parser.add_argument("fpga", type=Path)
args = parser.parse_args()
lines = args.log.read_text().splitlines()
metadata = [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith("EAT_CPU_META ")]
rows = [json.loads(line.split(" ", 1)[1]) for line in lines if line.startswith("EAT_CPU_RESULT ")]
fpga = json.loads(args.fpga.read_text())
assert len(metadata) == 1 and len(rows) == 6
assert metadata[0]["machine"] == "aarch64" and len(metadata[0]["cpu_affinity"]) == 1
assert {r["case"] for r in rows} == {r["case"] for r in fpga["runs"]}
audit = []
for row in rows:
    samples = row["latency_ns_by_window"]
    assert len(samples) == 5 and all(len(window) == 10 for window in samples)
    flattened = sorted(ns for window in samples for ns in window)
    assert all(ns > 0 for ns in flattened)
    assert row["median_ns"] == statistics.median(flattened)
    assert row["p95_ns"] == flattened[47]
    checks = [r for r in fpga["runs"] if r["case"] == row["case"]]
    assert len(checks) == 3 and all(len(r["logits"]) == row["exact_logits_per_inference"] for r in checks)
    audit.append({
        "case": row["case"],
        "arm_inferences": len(flattened),
        "arm_exact_logit_comparisons": len(flattened) * row["exact_logits_per_inference"],
        "arm_median_ms": row["median_ns"] / 1e6,
        "arm_p95_ms": row["p95_ns"] / 1e6,
        "fpga_smoke_median_host_input_to_logits_ms": 1e3 * statistics.median(
            r["host_input_to_logits_seconds"] for r in checks
        ),
    })
print(json.dumps({"cpu": metadata[0], "fixture_comparison": audit}, indent=2))
