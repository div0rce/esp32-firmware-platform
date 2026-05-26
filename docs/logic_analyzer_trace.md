# Logic Analyzer Trace

## Purpose

This document describes the captured logic-analyzer evidence on the firmware
GPIO trace pins, alongside the repeatable procedure that produced it.
Companion artifacts:

- `artifacts/hardware/logic_analyzer_trace.csv` — raw transitions export.
- `artifacts/hardware/logic_analyzer_trace_summary.json` — parsed per-channel
  timing statistics.

For the oscilloscope evidence on the same trace pins see
`docs/hardware_oscilloscope_trace.md`.

## Signals

| Signal | GPIO | Analyzer channel | Purpose |
|---|---:|---:|---|
| sample trace | 4 | CH0 | Sensor sample execution cadence |
| telemetry trace | 5 | CH1 | Telemetry emission cadence |
| fault trace | 6 | CH2 | Fault-check cadence |

Trace identifiers are exposed through
`components/app_core/include/platform_hal.h`; XIAO trace pin assignments are
defined in `include/app_config.h` when trace pins are enabled. `TRACE_LOOP` on
GPIO 7 (cooperative backend only) was not connected for the captured RTOS
session.

## Capture Setup

- Board: Seeed Studio XIAO ESP32S3.
- Firmware: `build-rtos/esp32_firmware_platform.elf` (RTOS backend, trace pins
  enabled).
- Analyzer: Saleae Logic Pro 8.
- Sample rate: 24 MHz.
- Capture window: 1.0 s.
- Trigger: rising edge on CH2 (TRACE_FAULT).
- Input condition: potentiometer near midpoint, no fault injected.
- Analyzer ground tied to the XIAO ground pin; CH0–CH2 connected to GPIO 4–6.

## Procedure

1. Build a trace-enabled RTOS firmware image and flash the board.
2. Confirm serial telemetry is emitting `state=TRANSMIT` lines at 115200 baud.
3. Arm the analyzer with the trigger above and start the capture.
4. Let the firmware run undisturbed for the full window with the potentiometer
   near midpoint.
5. Export transitions to `artifacts/hardware/logic_analyzer_trace.csv`
   (`Time[s]`, `Channel 0`, `Channel 1`, `Channel 2` columns).
6. Run `python scripts/parse_logic_trace.py
   artifacts/hardware/logic_analyzer_trace.csv --json-out /tmp/raw.json` to
   verify the parser accepts the CSV.
7. Refresh `artifacts/hardware/logic_analyzer_trace_summary.json` with the
   capture metadata and per-signal statistics.

## Metrics

The parser computes, per channel:

- Rising-edge count over the capture window.
- Mean, min, max, p50, p95, and p99 inter-edge interval (ms).
- Worst absolute jitter (`max |interval − mean|`, ms).

## Captured Results (RTOS backend, midpoint input)

| Signal | Expected period | Edges | Mean interval | p99 interval | Max interval | Worst jitter |
|---|---:|---:|---:|---:|---:|---:|
| sample trace (CH0) | 100 ms | 10 | 100.008 ms | 100.150 ms | 100.150 ms | 0.142 ms |
| telemetry trace (CH1) | 250 ms | 4 | 250.043 ms | 250.180 ms | 250.180 ms | 0.183 ms |
| fault trace (CH2) | 50 ms | 20 | 50.002 ms | 50.110 ms | 50.110 ms | 0.108 ms |

Mean periods land within ±0.05 ms of the configured cadences in
`include/app_config.h`. Worst-case jitter across all three signals stays
below one FreeRTOS tick (1 ms) for the captured window.

## Limitations

This is a bounded, single one-second capture on one board under midpoint
input. It is selected evidence of trace-pin cadence under that condition; it
is not timing closure, deterministic behavior across all loads, long-run
stability, or proof of behavior under fault injection.
