"""Summarize a finished held-out run without conflating exactness and accuracy."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct


def nearest_rank(samples, percentile):
    return sorted(samples)[math.ceil(percentile * len(samples)) - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--clock-hz", type=int, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.fixture / "holdout.json").read_text())
    count = manifest["frames"]
    labels = (args.fixture / "labels.bin").read_bytes()
    labels = struct.unpack(f"<{count}i", labels)
    results = []
    for case, spec in manifest["cases"].items():
        expected = (args.fixture / spec["expected"]).read_bytes()
        if hashlib.sha256(expected).hexdigest() != spec["expected_sha256"]:
            raise ValueError(f"{case}: reference checksum mismatch")
        classes = len(expected) // (4 * count)
        if classes not in (6, 35) or len(expected) != count * classes * 4:
            raise ValueError(f"{case}: invalid logit count")
        reference = list(struct.iter_unpack(f"<{classes}i", expected))
        stream = args.results / f"{case}.jsonl"
        rows = [json.loads(line) for line in stream.read_text().splitlines()]
        if len(rows) != count:
            raise ValueError(f"{case}: expected {count} board records, got {len(rows)}")
        errors = correct = reference_correct = 0
        latency = []
        device_time = []
        active_macs = []
        expected_tokens = next((pair for mode, pair in {
            "quality": (32, 0), "balanced": (24, 2), "energy_saver": (16, 4)
        }.items() if f"_{mode}_" in case), None)
        for index, (row, gold, label) in enumerate(zip(rows, reference, labels)):
            assert row["index"] == index and row["label"] == label
            actual = row["logits"]
            assert len(actual) == classes
            errors += sum(a != b for a, b in zip(actual, gold))
            correct += max(range(classes), key=actual.__getitem__) == label
            reference_correct += max(range(classes), key=gold.__getitem__) == label
            counters = row["counters"]
            assert len(counters) == 11 and counters[0] == row["kernel_cycles"] and counters[1] == 1
            assert counters[2] > 0
            assert counters[7:9] == [manifest["frame_bytes"], classes * 4]
            assert expected_tokens is None or tuple(counters[9:11]) == expected_tokens
            active_macs.append(counters[2])
            latency.append(1000 * row["host_input_to_logits_seconds"])
            device_time.append(1000 * row["kernel_cycles"] / args.clock_hz)
        summary = {
            "case": case, "frames": count, "logit_comparisons": count * classes,
            "mismatching_logits": errors, "board_correct": correct,
            "board_accuracy": correct / count, "reference_correct": reference_correct,
            "active_mac_products_min": min(active_macs),
            "active_mac_products_max": max(active_macs),
            "retained_and_summary_tokens": expected_tokens,
            "kernel_median_ms": statistics.median(device_time),
            "kernel_p95_ms": nearest_rank(device_time, 0.95),
            "host_input_to_logits_median_ms": statistics.median(latency),
            "host_input_to_logits_p95_ms": nearest_rank(latency, 0.95),
            "board_log_sha256": hashlib.sha256(stream.read_bytes()).hexdigest(),
            "input_sha256": spec["input_sha256"],
            "reference_logit_sha256": spec["expected_sha256"],
        }
        results.append(summary)
    print(json.dumps({"pl_clock_hz": args.clock_hz,
                      "dataset_archive_sha256": manifest.get("dataset_archive_sha256"),
                      "results": results}, indent=2))


if __name__ == "__main__":
    main()
