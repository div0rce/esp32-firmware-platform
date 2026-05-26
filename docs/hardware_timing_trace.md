# Hardware Timing Trace

## Overview

The firmware includes optional GPIO trace points for observing scheduling
cadence outside UART telemetry. Existing committed oscilloscope evidence is
documented in `docs/hardware_oscilloscope_trace.md`. Logic-analyzer evidence is
not currently measured in this repo; the capture path is documented in
`docs/logic_analyzer_trace.md`.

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
- Logic-analyzer path: `docs/logic_analyzer_trace.md` and placeholder artifacts
  under `artifacts/hardware/`.

The previous Saleae-style measurement wording has been removed because no raw
logic-analyzer capture is committed with this repository.

## Trace Analysis

Future logic-analyzer CSVs can be parsed with:

```bash
python scripts/parse_logic_trace.py trace.csv --json-out out.json
```

The parser detects rising edges on each channel and computes inter-edge timing
statistics. It should only be used as evidence when the input CSV is a real
capture, not a placeholder.

## Evidence Boundary

The committed oscilloscope artifact is bounded physical bench evidence. The
logic-analyzer files added for future capture are placeholders and do not prove
timing behavior, timing closure, or determinism across load conditions.
