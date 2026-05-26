# Factory Test Protocol

## Overview

The serial factory test validates a freshly flashed board before it leaves
the bench. The test runner opens a USB serial connection, reads firmware
telemetry for a configurable window, and evaluates six pass/fail checks.
Results are written to stdout as JSON and optionally to a file for archival.

Exit code 0 = PASS. Exit code 1 = FAIL.

## Checks

| Check | Condition | Failure reason |
|---|---|---|
| `serial_open` | Serial port opens without error | `SERIAL_OPEN_FAILED` |
| `self_test_pass` | `event=SELF_TEST,...,result=PASS` seen in stream | `SELF_TEST_PASS` |
| `telemetry_seen` | ≥ 5 sample lines parsed | `TELEMETRY_SEEN` |
| `adc_sane` | `adc_raw` in [`--adc-min`, `--adc-max`] | `ADC_SANE` |
| `fault_none` | No `event=FAULT_EVENT` line seen | `FAULT_NONE` |
| `heap_above_floor` | `heap_min` ≥ `--heap-floor` | `HEAP_ABOVE_FLOOR` |

On failure, `failure_reason` names the first check that did not pass (in the
order above). All six checks must pass within the test window for a PASS result.

## Telemetry Lines Matched

The parser matches the actual firmware format from `src/telemetry_format.c`:

```
# Self-test result (emitted once at boot):
timestamp_ms=42,event=SELF_TEST,...,result=PASS,...

# Sample line (emitted every SAMPLE_PERIOD_MS = 100 ms):
timestamp_ms=N,state=TRANSMIT,adc_raw=N,voltage_mv=N,fault=NONE

# Fault event (if a fault fires):
timestamp_ms=N,event=FAULT_EVENT,fault=NAME

# Runtime health (RTOS backend, every TELEMETRY_PERIOD_MS = 250 ms):
timestamp_ms=N,event=RUNTIME_HEALTH,...,heap_min=N,...
```

## Tool

```
tools/factory_test/run_factory_test.py
```

### Usage

```bash
python tools/factory_test/run_factory_test.py \
    --port /dev/cu.usbmodem101 \
    --baud 115200 \
    --timeout 20 \
    --heap-floor 200000 \
    --adc-min 50 \
    --adc-max 4000 \
    --out artifacts/factory/latest_result.json
```

| Argument | Default | Description |
|---|---|---|
| `--port` | required | Serial port (e.g. `/dev/cu.usbmodem101`, `/dev/ttyUSB0`) |
| `--baud` | 115200 | Baud rate |
| `--timeout` | 20 s | Test window; fail if not all checks pass within this time |
| `--heap-floor` | 200,000 bytes | Minimum acceptable `heap_min` value |
| `--adc-min` | 50 | Minimum valid `adc_raw` value |
| `--adc-max` | 4000 | Maximum valid `adc_raw` value |
| `--out` | None | Write JSON result to file (parent dirs created automatically) |

### Pass Output

```json
{
  "result": "PASS",
  "failure_reason": null,
  "checks": {
    "serial_open": true,
    "self_test_pass": true,
    "telemetry_seen": true,
    "adc_sane": true,
    "fault_none": true,
    "heap_above_floor": true
  },
  "telemetry_packets": 14,
  "last_adc_raw": 1856,
  "last_fault": "NONE",
  "min_heap_seen": 278832
}
```

### Fail Output (example: ADC out of range)

```json
{
  "result": "FAIL",
  "failure_reason": "ADC_SANE",
  "checks": {
    "serial_open": true,
    "self_test_pass": true,
    "telemetry_seen": true,
    "adc_sane": false,
    "fault_none": false,
    "heap_above_floor": true
  },
  "telemetry_packets": 8,
  "last_adc_raw": 4091,
  "last_fault": "ADC_OUT_OF_RANGE",
  "min_heap_seen": 279040
}
```

## CI Compatibility

The tool has no hardware dependency beyond `pyserial`. For CI without physical
hardware, the factory test is validated by:

1. Running `python tools/factory_test/run_factory_test.py --help` to confirm
   the argument parser is importable and correct.
2. Reviewing sample result JSONs in `artifacts/factory/` against the schema.

Live factory test execution requires a connected board; it is not part of the
automated CI pipeline.

## Sample Artifacts

- `artifacts/factory/sample_pass.json` — all checks passed
- `artifacts/factory/sample_fail_adc.json` — ADC out of range at test time
- `artifacts/factory/sample_fail_watchdog.json` — heap below floor (indicates
  memory pressure or leak during extended test window)

## Dependencies

```
pyserial
```

Install: `pip install pyserial`
