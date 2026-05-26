# Logic Analyzer Trace

## Purpose

This document defines the capture path for future logic-analyzer evidence on
GPIO trace pins. It is not measured evidence until a real logic-analyzer capture
and summary are committed.

## Signals

| Signal | GPIO | Purpose |
|---|---:|---|
| sample trace | TBD | Measures sensor sample execution cadence |
| telemetry trace | TBD | Measures telemetry emission cadence |
| fault trace | TBD | Measures fault-check cadence |
| button/recovery trace | TBD | Measures ISR-to-recovery latency if wired |

The firmware already exposes trace identifiers through
`components/app_core/include/platform_hal.h`; XIAO trace pin assignments are
defined in `include/app_config.h` when trace pins are enabled.

## Capture Setup

- Use a real logic analyzer with enough channels for the selected trace pins.
- Connect analyzer ground to the ESP32S3 ground.
- Connect channels to the selected GPIO trace pins.
- Record the sample rate, capture duration, board target, firmware commit, and
  enabled backend before treating the data as evidence.

## Procedure

1. Build a trace-enabled firmware image.
2. Flash the selected backend and confirm serial telemetry is active.
3. Start the logic-analyzer capture.
4. Exercise the normal midpoint input case first.
5. Export raw edge data to `artifacts/hardware/logic_analyzer_trace.csv`.
6. Parse the capture and write summary data to
   `artifacts/hardware/logic_analyzer_trace_summary.json`.
7. Update this document with measured values only after the raw capture is
   committed.

## Metrics

- Capture duration.
- Sample rate.
- Rising-edge intervals for sample, telemetry, and fault trace signals.
- p99 and maximum interval per periodic trace signal.
- ISR-to-recovery latency if a button/recovery trace signal is wired.

## Current Status

`artifacts/hardware/logic_analyzer_trace.csv` and
`artifacts/hardware/logic_analyzer_trace_summary.json` are placeholders. They
define the expected artifact shape but do not contain measured data.

## Limitations

This document is a capture path, not measured evidence, until real logic
analyzer data is committed. Placeholder CSV and JSON files must not be cited as
proof of timing behavior.
