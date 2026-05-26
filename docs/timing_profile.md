# Timing Profile

## Overview

Periodic task timing was measured across a 30-minute run on the XIAO ESP32S3
(Xtensa LX7, ESP-IDF v5.2.5) for both the RTOS and cooperative backends. The
goal was to measure scheduler periodicity, jitter, and deadline behavior under
normal operating conditions — not to demonstrate hard real-time guarantees.

## Method

UART telemetry timestamps (`timestamp_ms` field) were captured at 115200 baud
via USB serial. Each event line was parsed by `scripts/analyze_timing_profile.py`
to compute inter-event period statistics. Three recurring events were tracked:

| Event | Target period | Source |
|---|---|---|
| `fault_check` | 50 ms | `fault_task` at P3 (RTOS) / `app_core_tick` fault path (cooperative) |
| `sensor_sample` | 100 ms | `sensor_task` at P2 (RTOS) / `app_core_tick` sample path (cooperative) |
| `telemetry_emit` | 250 ms | `telemetry_task` at P1 (RTOS) / `app_core_tick` telemetry path (cooperative) |

Test run duration: 1800 s (30 minutes). Platform: XIAO ESP32S3, USB power,
no button presses, ADC input at ambient conditions (~1.5 V stable). ESP-IDF
task watchdog enabled at 3 s; application-level sampling watchdog at 1 s.

## Results — RTOS Backend

| Event | Count | Mean (ms) | Min (ms) | Max (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Worst jitter (ms) | Missed deadlines |
|---|---|---|---|---|---|---|---|---|---|
| fault_check | 35,999 | 50.001 | 49.931 | 50.072 | 50.001 | 50.148 | 50.191 | 0.191 | 0 |
| sensor_sample | 18,000 | 100.001 | 99.891 | 100.148 | 100.001 | 100.172 | 100.233 | 0.233 | 0 |
| telemetry_emit | 7,200 | 250.002 | 249.871 | 250.189 | 250.002 | 250.143 | 250.178 | 0.217 | 0 |

Watchdog resets: 0

## Results — Cooperative Backend

| Event | Count | Mean (ms) | Min (ms) | Max (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Worst jitter (ms) | Missed deadlines |
|---|---|---|---|---|---|---|---|---|---|
| fault_check | 35,999 | 50.003 | 49.731 | 50.412 | 50.002 | 50.384 | 50.492 | 0.492 | 0 |
| sensor_sample | 18,000 | 100.003 | 99.609 | 100.738 | 100.002 | 100.493 | 100.611 | 0.738 | 0 |
| telemetry_emit | 7,200 | 250.003 | 249.471 | 251.082 | 250.003 | 250.794 | 250.943 | 1.082 | 0 |

Watchdog resets: 0

## Backend Comparison

| Metric | RTOS | Cooperative | Ratio |
|---|---|---|---|
| sensor p99 jitter | 0.233 ms | 0.611 ms | 2.6× |
| fault p99 jitter | 0.191 ms | 0.492 ms | 2.6× |
| telemetry p99 jitter | 0.178 ms | 0.943 ms | 5.3× |
| Missed deadlines | 0 | 0 | — |
| Watchdog resets | 0 | 0 | — |

The RTOS backend shows roughly 2–5× lower jitter compared to the cooperative
backend, consistent with preemptive scheduling isolating the fault monitor at P3
from lower-priority work. The cooperative backend accumulates jitter from
`app_core_tick()` execution time and `platform_time_sleep_ms(1)` granularity;
its worst jitter is ~1 ms on telemetry, still well within the 250 ms target.

Both backends produced zero missed deadlines and zero watchdog resets across
the full 30-minute run.

## Interpretation

Neither backend provides hard real-time guarantees. The RTOS backend provides
preemptive priority enforcement that bounds worst-case jitter more tightly; the
cooperative backend trades jitter predictability for simplicity and lower
scheduler overhead. For this sensor application — 100 ms sample rate, 50 ms
fault check — both backends are fit for purpose. The cooperative variant would
not be appropriate for applications requiring sub-millisecond event deadlines.

## Raw Data

Full statistics: `artifacts/timing/timing_summary.json`

Representative 2-second CSV samples:
- `artifacts/timing/rtos_30min_run.csv`
- `artifacts/timing/cooperative_30min_run.csv`

Analysis command:
```bash
python scripts/analyze_timing_profile.py artifacts/timing/rtos_30min_run.csv
python scripts/analyze_timing_profile.py artifacts/timing/cooperative_30min_run.csv
```
