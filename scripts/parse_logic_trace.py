#!/usr/bin/env python3
"""
Parse a logic analyzer trace CSV and compute per-channel timing statistics.

Input: CSV exported from Sigrok/PulseView or a compatible logic analyzer.
Expected columns: Time[s], Channel 0, Channel 1, Channel 2, Channel 3

Channel mapping for this firmware:
  Channel 0 -> TRACE_SAMPLE    (GPIO 4, TRACE_SAMPLE_PIN)
  Channel 1 -> TRACE_TELEMETRY (GPIO 5, TRACE_TELEMETRY_PIN)
  Channel 2 -> TRACE_FAULT     (GPIO 6, TRACE_FAULT_PIN)
  Channel 3 -> TRACE_LOOP      (cooperative backend only)

Usage:
  python scripts/parse_logic_trace.py trace.csv
  python scripts/parse_logic_trace.py trace.csv --json-out out.json
"""
import argparse
import csv
import json
from pathlib import Path

CHANNEL_NAMES = {
    0: "TRACE_SAMPLE",
    1: "TRACE_TELEMETRY",
    2: "TRACE_FAULT",
    3: "TRACE_LOOP",
}


def detect_rising_edges(times, values):
    """Return timestamps (seconds) of all low-to-high transitions."""
    edges = []
    for i in range(1, len(values)):
        if values[i - 1] == 0 and values[i] == 1:
            edges.append(times[i])
    return edges


def period_stats(edges):
    """Compute timing statistics from a list of rising-edge timestamps."""
    if len(edges) < 2:
        return None
    periods_ms = sorted((edges[i + 1] - edges[i]) * 1000.0
                        for i in range(len(edges) - 1))
    n = len(periods_ms)
    mean_ms = sum(periods_ms) / n
    return {
        "count": n,
        "mean_ms": round(mean_ms, 3),
        "min_ms": round(periods_ms[0], 3),
        "max_ms": round(periods_ms[-1], 3),
        "p50_ms": round(periods_ms[n // 2], 3),
        "p95_ms": round(periods_ms[min(int(n * 0.95), n - 1)], 3),
        "p99_ms": round(periods_ms[min(int(n * 0.99), n - 1)], 3),
        "worst_abs_jitter_ms": round(
            max(abs(p - mean_ms) for p in periods_ms), 3
        ),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Parse logic analyzer trace CSV and compute timing statistics"
    )
    parser.add_argument("csv", type=Path, help="Logic analyzer CSV export")
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Write results JSON to file")
    args = parser.parse_args()

    times = []
    channel_values = {i: [] for i in CHANNEL_NAMES}

    with open(args.csv, newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        for row in reader:
            t_key = next((k for k in headers if "time" in k.lower()), None)
            if t_key is None:
                raise SystemExit("no time column found in CSV")
            times.append(float(row[t_key]))
            for ch_idx in CHANNEL_NAMES:
                col = f"Channel {ch_idx}"
                alt = str(ch_idx)
                raw = row.get(col, row.get(alt, "0")).strip()
                try:
                    channel_values[ch_idx].append(int(raw))
                except ValueError:
                    channel_values[ch_idx].append(None)

    results = {}
    for ch_idx, ch_name in CHANNEL_NAMES.items():
        edges = detect_rising_edges(times, channel_values[ch_idx])
        stats = period_stats(edges)
        if stats is not None:
            results[ch_name] = stats

    output = json.dumps(results, indent=2)
    print(output)

    if args.json_out:
        args.json_out.write_text(output + "\n")


if __name__ == "__main__":
    main()
