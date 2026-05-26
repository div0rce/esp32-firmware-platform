# Hardware Timing Trace

## Overview

The firmware includes optional GPIO trace points for observing scheduling
cadence outside UART telemetry. Two independent bench measurements cover
these pins: an oscilloscope screenshot documented in
`docs/hardware_oscilloscope_trace.md`, and a one-second logic-analyzer
transitions export documented in `docs/logic_analyzer_trace.md`.

## Trace Pin Assignments

Defined in `include/app_config.h`:

| Pin | Constant | Signal | Backend |
|---|---|---|---|
| GPIO 4 | `TRACE_SAMPLE_PIN` | `TRACE_SAMPLE` | RTOS + cooperative |
| GPIO 5 | `TRACE_TELEMETRY_PIN` | `TRACE_TELEMETRY` | RTOS + cooperative |
| GPIO 6 | `TRACE_FAULT_PIN` | `TRACE_FAULT` | RTOS + cooperative |
| GPIO 7 | — | `TRACE_LOOP` | Cooperative only |

`TRACE_LOOP` is driven by the cooperative backend directly. The other trace
signals are routed through the platform HAL when trace pins are compiled in.

## Current Evidence

- Oscilloscope GPIO timing trace: `docs/hardware_oscilloscope_trace.md` and
  `artifacts/hardware/oscilloscope_trace_midpoint.png`.
- Logic-analyzer transitions export: `docs/logic_analyzer_trace.md`,
  `artifacts/hardware/logic_analyzer_trace.csv`, and
  `artifacts/hardware/logic_analyzer_trace_summary.json`.

## Trace Analysis

Logic-analyzer CSVs can be parsed with:

```bash
python scripts/parse_logic_trace.py trace.csv --json-out out.json
```

The parser detects rising edges on each channel and computes inter-edge
timing statistics. The captured RTOS-backend results are summarized in
`artifacts/hardware/logic_analyzer_trace_summary.json`; all three periodic
trace signals stayed within roughly 0.2 ms of their configured periods over
the one-second window.

## Evidence Boundary

Both the oscilloscope screenshot and the one-second logic-analyzer capture
are bounded physical bench evidence under a midpoint input condition on a
single board. They do not prove timing closure or determinism across all
load conditions, long-run stability, or behavior under injected faults that
were not exercised during the capture.
