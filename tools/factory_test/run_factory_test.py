#!/usr/bin/env python3
"""
Serial factory test runner for ESP32 firmware.

Opens the target serial port, reads firmware telemetry for --timeout seconds,
and validates that the board passes a set of checks. Writes a JSON result to
stdout and optionally to --out.

Exit 0 = PASS, Exit 1 = FAIL.

Matches actual firmware telemetry format from src/telemetry_format.c:
  Self-test:      timestamp_ms=N,event=SELF_TEST,...,result=PASS|FAIL,...
  Sample line:    timestamp_ms=N,state=TRANSMIT,adc_raw=N,voltage_mv=N,fault=NAME
  Runtime health: timestamp_ms=N,event=RUNTIME_HEALTH,...,heap_min=N,...
  Fault event:    timestamp_ms=N,event=FAULT_EVENT,fault=NAME

Usage:
  python tools/factory_test/run_factory_test.py \\
    --port /dev/cu.usbmodem101 \\
    --baud 115200 \\
    --timeout 20 \\
    --out artifacts/factory/latest_result.json
"""
import argparse
import json
import re
import time
from pathlib import Path

import serial

SELF_TEST_RE = re.compile(r"event=SELF_TEST.*result=(?P<result>PASS|FAIL)")
SAMPLE_RE = re.compile(
    r"timestamp_ms=\d+,state=\w+,adc_raw=(?P<adc_raw>\d+)"
    r",voltage_mv=\d+,fault=(?P<fault>[A-Z0-9_]+)"
)
HEALTH_RE = re.compile(r"event=RUNTIME_HEALTH.*heap_min=(?P<heap_min>\d+)")
FAULT_EVENT_RE = re.compile(r"event=FAULT_EVENT")


def default_result():
    return {
        "result": "FAIL",
        "failure_reason": None,
        "checks": {
            "serial_open": False,
            "self_test_pass": False,
            "telemetry_seen": False,
            "adc_sane": False,
            "fault_none": False,
            "heap_above_floor": False,
        },
        "telemetry_packets": 0,
        "last_adc_raw": None,
        "last_fault": None,
        "min_heap_seen": None,
    }


def first_failure(checks):
    for name, passed in checks.items():
        if not passed:
            return name.upper()
    return "UNKNOWN"


def emit(result, out_path):
    text = json.dumps(result, indent=2) + "\n"
    print(text)
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text)


def main():
    parser = argparse.ArgumentParser(
        description="Serial factory test runner for ESP32 firmware"
    )
    parser.add_argument("--port", required=True,
                        help="Serial port (e.g. /dev/cu.usbmodem101)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--timeout", type=float, default=20.0,
                        help="Test window in seconds")
    parser.add_argument("--heap-floor", type=int, default=200000,
                        help="Minimum acceptable heap_min bytes (default 200000)")
    parser.add_argument("--adc-min", type=int, default=50,
                        help="Minimum valid ADC raw value (default 50)")
    parser.add_argument("--adc-max", type=int, default=4000,
                        help="Maximum valid ADC raw value (default 4000)")
    parser.add_argument("--out", type=Path, default=None,
                        help="Write JSON result to file")
    args = parser.parse_args()

    result = default_result()
    deadline = time.monotonic() + args.timeout
    fault_event_seen = False
    adc_out_of_range_seen = False

    try:
        ser = serial.Serial(args.port, args.baud, timeout=0.25)
        result["checks"]["serial_open"] = True
    except Exception as exc:
        result["failure_reason"] = f"SERIAL_OPEN_FAILED: {exc}"
        emit(result, args.out)
        raise SystemExit(1)

    with ser:
        while time.monotonic() < deadline:
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode(errors="replace").strip()

            m = SELF_TEST_RE.search(line)
            if m:
                result["checks"]["self_test_pass"] = m.group("result") == "PASS"

            m = SAMPLE_RE.search(line)
            if m:
                adc_raw = int(m.group("adc_raw"))
                fault = m.group("fault")
                result["telemetry_packets"] += 1
                result["last_adc_raw"] = adc_raw
                result["last_fault"] = fault
                result["checks"]["telemetry_seen"] = result["telemetry_packets"] >= 5
                if args.adc_min <= adc_raw <= args.adc_max:
                    if not adc_out_of_range_seen:
                        result["checks"]["adc_sane"] = True
                else:
                    result["checks"]["adc_sane"] = False
                    adc_out_of_range_seen = True
                if fault == "NONE" and not fault_event_seen:
                    result["checks"]["fault_none"] = True

            m = HEALTH_RE.search(line)
            if m:
                heap_min = int(m.group("heap_min"))
                if result["min_heap_seen"] is None or heap_min < result["min_heap_seen"]:
                    result["min_heap_seen"] = heap_min
                result["checks"]["heap_above_floor"] = (result["min_heap_seen"] >= args.heap_floor)

            if FAULT_EVENT_RE.search(line):
                result["checks"]["fault_none"] = False
                fault_event_seen = True

            if all(result["checks"].values()):
                result["result"] = "PASS"
                break

    if result["result"] != "PASS":
        result["failure_reason"] = first_failure(result["checks"])

    emit(result, args.out)
    if result["result"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
