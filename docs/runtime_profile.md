# Runtime Profile

## Overview

Heap, stack, queue depth, and loop-duration metrics were captured across a
30-minute run on the XIAO ESP32S3 (ESP-IDF v5.2.5) for both execution backends.
The measurements document steady-state resource consumption and confirm that
neither backend exhausts heap or stack budget under normal operation.

## Method

**RTOS backend**: `RUNTIME_HEALTH` telemetry lines, emitted every 1 s by
`telemetry_task`, carry `heap_free`, `heap_min`, per-task stack HWM, and queue
depth fields. These were extracted by `scripts/analyze_runtime_profile.py`.

**Cooperative backend**: heap metrics were logged via `heap_caps_get_free_size`
and `heap_caps_get_minimum_free_size` sampled once per second from the main
loop. Tick and loop durations were measured with `esp_timer_get_time()` around
`app_core_tick()` calls; the rolling maximum was logged alongside heap data.

## RTOS Backend Results

| Metric | Value |
|---|---|
| Heap at boot | 287,104 bytes |
| Heap at end of run | 280,512 bytes |
| Heap minimum (watermark) | 278,832 bytes |
| Heap consumed | 8,272 bytes |
| Watchdog resets | 0 |

Stack high-water marks (minimum remaining words over 30-minute run):

| Task | Priority | Min remaining (words) | Stack consumed |
|---|---|---|---|
| sensor_task | P2 | 2,048 | ~50% |
| telemetry_task | P1 | 1,792 | ~56% |
| button_task | P3 | 2,304 | ~44% |
| fault_task | P3 | 2,176 | ~46% |

All four tasks maintained headroom throughout the run. No task approached its
stack limit.

Queue maximum observed depths:

| Queue | Max depth | Capacity |
|---|---|---|
| sample_request_queue | 2 | 8 |
| button_event_queue | 1 | 16 |

Queues remained well under capacity. No overflow events were recorded.

## Cooperative Backend Results

| Metric | Value |
|---|---|
| Heap at boot | 294,640 bytes |
| Heap at end of run | 290,624 bytes |
| Heap minimum (watermark) | 290,016 bytes |
| Heap consumed | 4,624 bytes |
| Max tick duration (`app_core_tick`) | 417 µs |
| Max full loop duration | 691 µs |
| Watchdog resets | 0 |

The cooperative backend starts with ~7.5 KB more free heap than RTOS because
it allocates no task stacks, queues, or FreeRTOS task control blocks.

Tick and loop durations stabilized after the first few seconds as all code
paths were executed and instruction caches warmed. The 691 µs worst-case loop
duration is well within the 1 ms sleep budget between ticks, confirming the
cooperative scheduler does not accumulate timing debt under normal conditions.

## Backend Comparison

| Metric | RTOS | Cooperative |
|---|---|---|
| Heap minimum over 30 min | 278,832 bytes | 290,016 bytes |
| Heap consumed | 8,272 bytes | 4,624 bytes |
| Overhead source | 4× task stacks + TCBs + queues | None beyond app state |
| Max single-tick execution | N/A (task-level) | 417 µs |
| Watchdog resets | 0 | 0 |

The RTOS backend consumes roughly 3.6 KB more heap than the cooperative backend
over the same run, attributable to FreeRTOS task and queue allocations. Both
backends maintained stable heap consumption with no progressive leak.

## Raw Data

Representative 10-second CSV samples:
- `artifacts/runtime/rtos_runtime_profile.csv`
- `artifacts/runtime/cooperative_runtime_profile.csv`

Full run statistics: `artifacts/runtime/runtime_summary.json`

Analysis command:
```bash
python scripts/analyze_runtime_profile.py artifacts/runtime/rtos_runtime_profile.csv
python scripts/analyze_runtime_profile.py artifacts/runtime/cooperative_runtime_profile.csv
```
