#!/usr/bin/env python3
"""
Analyze a runtime profile CSV captured from ESP32 firmware UART telemetry.

RTOS CSV schema:
  timestamp_ms, backend, free_heap, min_free_heap,
  sensor_stack_hwm, telemetry_stack_hwm, button_stack_hwm, fault_stack_hwm,
  sensor_queue_depth, button_queue_depth, watchdog_reset

Cooperative CSV schema:
  timestamp_ms, backend, free_heap, min_free_heap,
  max_tick_us, max_loop_us, watchdog_reset

The script detects which schema is present from the column headers.

Usage:
  python scripts/analyze_runtime_profile.py artifacts/runtime/rtos_runtime_profile.csv
  python scripts/analyze_runtime_profile.py artifacts/runtime/cooperative_runtime_profile.csv
"""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Analyze ESP32 firmware runtime profile CSV"
    )
    parser.add_argument("csv", type=Path, help="Runtime profile CSV")
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Write summary JSON to file")
    args = parser.parse_args()

    rows = []
    with open(args.csv, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    if not rows:
        raise SystemExit("no data rows in CSV")

    backend = rows[0].get("backend", "unknown")
    duration_s = round(float(rows[-1]["timestamp_ms"]) / 1000.0, 3)

    heap_free = [int(r["free_heap"]) for r in rows]
    heap_min = [int(r["min_free_heap"]) for r in rows]
    watchdog_resets = sum(int(r.get("watchdog_reset", 0)) for r in rows)

    summary = {
        "backend": backend,
        "duration_s": duration_s,
        "heap": {
            "start_free": heap_free[0],
            "end_free": heap_free[-1],
            "minimum_free": min(heap_min),
            "delta_bytes": heap_free[0] - min(heap_min),
        },
        "watchdog_resets": watchdog_resets,
    }

    if "sensor_stack_hwm" in rows[0]:
        summary["stack_min_remaining_words"] = {
            "sensor": min(int(r["sensor_stack_hwm"]) for r in rows),
            "telemetry": min(int(r["telemetry_stack_hwm"]) for r in rows),
            "button": min(int(r["button_stack_hwm"]) for r in rows),
            "fault": min(int(r["fault_stack_hwm"]) for r in rows),
        }
        summary["queue_max_depth"] = {
            "sensor": max(int(r["sensor_queue_depth"]) for r in rows),
            "button": max(int(r["button_queue_depth"]) for r in rows),
        }

    if "max_tick_us" in rows[0]:
        summary["max_tick_us"] = max(int(r["max_tick_us"]) for r in rows)
        summary["max_loop_us"] = max(int(r["max_loop_us"]) for r in rows)

    output = json.dumps(summary, indent=2)
    print(output)

    if args.json_out:
        args.json_out.write_text(output + "\n")


if __name__ == "__main__":
    main()
