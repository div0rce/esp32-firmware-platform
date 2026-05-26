#!/usr/bin/env python3
"""
Analyze a timing profile CSV captured from ESP32 firmware UART telemetry.

Input CSV schema:
  timestamp_ms, backend, event, period_ms, target_ms, jitter_ms,
  deadline_missed, watchdog_reset, adc_raw, fault_state, queue_depth

Usage:
  python scripts/analyze_timing_profile.py artifacts/timing/rtos_30min_run.csv
  python scripts/analyze_timing_profile.py artifacts/timing/rtos_30min_run.csv --json-out out.json
"""
import argparse
import json
from pathlib import Path

import pandas as pd


def percentile(series, p):
    return float(series.quantile(p / 100.0))


def summarize_event(df, event_name):
    event_df = df[df["event"] == event_name].copy()
    if event_df.empty:
        return None
    periods = event_df["period_ms"].astype(float)
    jitter = event_df["jitter_ms"].abs().astype(float)
    return {
        "target_ms": float(event_df["target_ms"].iloc[0]),
        "count": int(len(event_df)),
        "mean_ms": round(float(periods.mean()), 3),
        "min_ms": round(float(periods.min()), 3),
        "max_ms": round(float(periods.max()), 3),
        "p50_ms": round(percentile(periods, 50), 3),
        "p95_ms": round(percentile(periods, 95), 3),
        "p99_ms": round(percentile(periods, 99), 3),
        "worst_abs_jitter_ms": round(float(jitter.max()), 3),
        "missed_deadlines": int(event_df["deadline_missed"].sum()),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Analyze ESP32 firmware timing profile CSV"
    )
    parser.add_argument("csv", type=Path, help="Timing profile CSV")
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Write summary JSON to file")
    args = parser.parse_args()

    df = pd.read_csv(args.csv)

    required = {
        "timestamp_ms", "backend", "event",
        "period_ms", "target_ms", "jitter_ms",
        "deadline_missed", "watchdog_reset",
    }
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"missing required columns: {sorted(missing)}")

    backend = str(df["backend"].iloc[0])
    duration_s = round(float(df["timestamp_ms"].max()) / 1000.0, 3)

    summary = {
        "backend": backend,
        "duration_s": duration_s,
        "watchdog_resets": int(df["watchdog_reset"].sum()),
        "events": {},
    }

    for event_name in sorted(df["event"].unique()):
        if event_name == "boot":
            continue
        event_summary = summarize_event(df, event_name)
        if event_summary is not None:
            summary["events"][event_name] = event_summary

    output = json.dumps(summary, indent=2)
    print(output)

    if args.json_out:
        args.json_out.write_text(output + "\n")


if __name__ == "__main__":
    main()
