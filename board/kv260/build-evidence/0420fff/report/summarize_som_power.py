"""Summarize KV260 INA260 SOM rail measurements for five independent windows."""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import statistics


def integrate(samples, start, end):
    stamps = [row[0] for row in samples]
    if sorted(set(stamps)) != stamps or not stamps[0] <= start < end <= stamps[-1]:
        raise ValueError("Power samples do not strictly bracket the inference window")

    def at(timestamp):
        left = min(bisect_right(stamps, timestamp) - 1, len(samples) - 2)
        t0, p0 = samples[left]
        t1, p1 = samples[left + 1]
        return p0 + (p1 - p0) * (timestamp - t0) / (t1 - t0)

    points = [(start, at(start))]
    points.extend((t, p) for t, p in samples if start < t < end)
    points.append((end, at(end)))
    joules = sum((b[0] - a[0]) * (a[1] + b[1]) * 0.5e-15
                 for a, b in zip(points, points[1:]))
    return joules, len(points)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    report = []
    for line in args.input.read_text().splitlines():
        record = json.loads(line)
        windows = record["windows"]
        if len(windows) != 5 or any(len(w["inferences"]) != 20 for w in windows):
            raise ValueError(f"{record['case']}: incomplete telemetry experiment")
        entries = []
        for window in windows:
            start, end = window["start_ns"], window["end_ns"]
            joules, count = integrate(window["samples_ns_microwatts"], start, end)
            entries.append({"samples": count, "seconds": (end - start) / 1e9,
                            "average_watts": joules / ((end-start) / 1e9),
                            "millijoules_per_inference": 1000 * joules / len(window["inferences"])})
        report.append({"case": record["case"], "sensor": record["sensor"],
                       "boundary": record["boundary"],
                       "mean_watts": statistics.mean(w["average_watts"] for w in entries),
                       "median_millijoules_per_inference":
                           statistics.median(w["millijoules_per_inference"] for w in entries),
                       "windows": entries})
    if len(report) != 6:
        raise ValueError("Expected six telemetry cases")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
