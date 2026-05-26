#!/usr/bin/env python3
"""
Analyze runtime profile CSVs captured from ESP32 firmware telemetry.

Supported forms:
  python scripts/analyze_runtime_profile.py artifacts/runtime/rtos_runtime_profile.csv
  python scripts/analyze_runtime_profile.py artifacts/runtime/cooperative_runtime_profile.csv
  python scripts/analyze_runtime_profile.py --rtos rtos.csv --cooperative cooperative.csv --out summary.json

The single-file form is retained for CI compatibility. The multi-input form
combines RTOS and cooperative summaries into one JSON document.
"""
import argparse
import csv
import json
import statistics
from pathlib import Path


def read_rows(csv_path):
    if not csv_path.exists() or not csv_path.is_file():
        raise SystemExit(f"missing CSV file: {csv_path}")

    try:
        with csv_path.open(newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            rows = list(reader)
    except csv.Error as exc:
        raise SystemExit(f"malformed CSV file {csv_path}: {exc}") from exc

    return headers, rows


def numeric_columns(headers):
    return [header for header in headers if header and header != "backend"]


def parse_numeric_rows(rows, columns, csv_path):
    values = {column: [] for column in columns}
    for index, row in enumerate(rows, start=2):
        for column in columns:
            raw = row.get(column, "")
            try:
                values[column].append(float(raw))
            except ValueError as exc:
                raise SystemExit(
                    f"malformed CSV file {csv_path}: row {index} column {column} is not numeric"
                ) from exc
    return values


def stat_block(values):
    return {
        "min": min(values),
        "max": max(values),
        "mean": statistics.fmean(values),
    }


def normalize_number(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def normalize_tree(value):
    if isinstance(value, dict):
        return {key: normalize_tree(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_tree(item) for item in value]
    return normalize_number(value)


def analyze_csv(csv_path):
    headers, rows = read_rows(csv_path)
    if not rows:
        return {
            "status": "no_data",
            "path": str(csv_path),
        }

    columns = numeric_columns(headers)
    values = parse_numeric_rows(rows, columns, csv_path)
    backend = rows[0].get("backend", "unknown")

    summary = {
        "status": "ok",
        "path": str(csv_path),
        "backend": backend,
        "row_count": len(rows),
        "numeric_fields": {
            column: stat_block(column_values)
            for column, column_values in values.items()
            if column_values
        },
    }

    if "timestamp_ms" in values and values["timestamp_ms"]:
        summary["duration_s"] = round(
            (values["timestamp_ms"][-1] - values["timestamp_ms"][0]) / 1000.0, 3
        )

    if "free_heap" in values and "min_free_heap" in values:
        summary["heap"] = {
            "start_free": values["free_heap"][0],
            "end_free": values["free_heap"][-1],
            "minimum_free": min(values["min_free_heap"]),
            "delta_bytes": values["free_heap"][0] - min(values["min_free_heap"]),
        }

    if "watchdog_reset" in values:
        summary["watchdog_resets"] = sum(values["watchdog_reset"])

    if "sensor_stack_hwm" in values:
        summary["stack_min_remaining_words"] = {
            "sensor": min(values["sensor_stack_hwm"]),
            "telemetry": min(values["telemetry_stack_hwm"]),
            "button": min(values["button_stack_hwm"]),
            "fault": min(values["fault_stack_hwm"]),
        }
        summary["queue_max_depth"] = {
            "sensor": max(values["sensor_queue_depth"]),
            "button": max(values["button_queue_depth"]),
        }

    if "max_tick_us" in values:
        summary["max_tick_us"] = max(values["max_tick_us"])
        summary["max_loop_us"] = max(values["max_loop_us"])

    return normalize_tree(summary)


def write_output(summary, out_path):
    output = json.dumps(summary, indent=2)
    print(output)
    if out_path is not None:
        out_path.write_text(output + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze ESP32 firmware runtime profile CSV"
    )
    parser.add_argument("csv", nargs="?", type=Path, help="Runtime profile CSV")
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Write single-file summary JSON to file")
    parser.add_argument("--rtos", type=Path, default=None,
                        help="RTOS runtime profile CSV")
    parser.add_argument("--cooperative", type=Path, default=None,
                        help="Cooperative runtime profile CSV")
    parser.add_argument("--out", type=Path, default=None,
                        help="Write combined summary JSON to file")
    args = parser.parse_args()

    multi_mode = args.rtos is not None or args.cooperative is not None

    if multi_mode:
        if args.csv is not None:
            raise SystemExit("positional CSV cannot be combined with --rtos/--cooperative")
        summary = {}
        if args.rtos is not None:
            summary["rtos"] = analyze_csv(args.rtos)
        if args.cooperative is not None:
            summary["cooperative"] = analyze_csv(args.cooperative)
        if summary and all(item.get("status") == "no_data" for item in summary.values()):
            summary = {
                "status": "no_data",
                **summary,
            }
        else:
            summary = {
                "status": "ok",
                **summary,
            }
        write_output(summary, args.out)
        return

    if args.csv is None:
        raise SystemExit("provide a CSV path or --rtos/--cooperative inputs")

    write_output(analyze_csv(args.csv), args.json_out)


if __name__ == "__main__":
    main()
