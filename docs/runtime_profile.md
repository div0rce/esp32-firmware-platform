# Runtime Memory and Queue Profile

## Purpose

Heap, stack, queue depth, and loop-duration metrics can be captured from XIAO
ESP32S3 runtime telemetry for both execution backends. The committed CSV files
are bounded historical 10-second samples. They document observed resource
consumption during those samples; they should not be treated as proof of
behavior under all loads, longer durations, or future firmware changes.

This document distinguishes between telemetry fields the firmware can emit,
analysis scaffolding, and measured runtime profiling evidence. Header-only or
empty input CSVs are not evidence of measured behavior, and the analysis
script flags them as `no_data`.

## Metrics

| Metric | Why it matters |
|---|---|
| free heap | Runtime memory headroom |
| minimum free heap | Worst observed memory pressure |
| stack high-water mark | Stack sizing and overflow margin |
| queue depth | Backpressure and queue-capacity validation |
| task loop counters | Liveness and scheduling progress |
| watchdog reset count | Runtime failure detection |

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
| Heap at end of sample | 280,512 bytes |
| Heap minimum (watermark) | 278,832 bytes |
| Heap consumed | 8,272 bytes |
| Watchdog resets | 0 |

Stack high-water marks (minimum remaining words in the committed sample):

| Task | Priority | Min remaining (words) | Stack consumed |
|---|---|---|---|
| sensor_task | P2 | 2,048 | ~50% |
| telemetry_task | P1 | 1,792 | ~56% |
| button_task | P3 | 2,304 | ~44% |
| fault_task | P3 | 2,176 | ~46% |

All four tasks maintained headroom in the committed sample. No task approached
its stack limit.

Queue maximum observed depths in the committed sample:

| Queue | Max depth | Capacity |
|---|---|---|
| sample_request_queue | 1 | 8 |
| button_event_queue | 0 | 16 |

Queues remained well under capacity. No overflow events were recorded.

## Cooperative Backend Results

| Metric | Value |
|---|---|
| Heap at boot | 294,640 bytes |
| Heap at end of sample | 290,624 bytes |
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
cooperative scheduler did not accumulate timing debt in the committed sample.

## Backend Comparison

| Metric | RTOS | Cooperative |
|---|---|---|
| Heap minimum in committed sample | 278,832 bytes | 290,016 bytes |
| Heap consumed | 8,272 bytes | 4,624 bytes |
| Overhead source | 4× task stacks + TCBs + queues | None beyond app state |
| Max single-tick execution | N/A (task-level) | 417 µs |
| Watchdog resets | 0 | 0 |

The RTOS backend consumes roughly 3.6 KB more heap than the cooperative backend
over the same sample, attributable to FreeRTOS task and queue allocations.

## Collection Procedure

1. Build the selected backend.
2. Capture runtime-health telemetry for a bounded duration.
3. Export RTOS and cooperative rows to CSV.
4. Run `scripts/analyze_runtime_profile.py` in single-file or combined mode.
5. Treat generated summaries as evidence only when the input CSVs are real
   captures and are committed with the summary.

## Analysis Script

Single-file compatibility mode:

```bash
python scripts/analyze_runtime_profile.py artifacts/runtime/rtos_runtime_profile.csv
python scripts/analyze_runtime_profile.py artifacts/runtime/cooperative_runtime_profile.csv
```

Combined summary mode:

```bash
python scripts/analyze_runtime_profile.py \
  --rtos artifacts/runtime/rtos_runtime_profile.csv \
  --cooperative artifacts/runtime/cooperative_runtime_profile.csv \
  --out artifacts/runtime/runtime_summary.json
```

Header-only or empty templates return a `no_data` status instead of being
treated as measured evidence.

## Current Results

The current committed CSVs contain historical 10-second samples and support the
tables above. Regenerate `artifacts/runtime/runtime_summary.json` only from real
captured CSVs.

## Raw Data

Committed 10-second CSV samples:
- `artifacts/runtime/rtos_runtime_profile.csv`
- `artifacts/runtime/cooperative_runtime_profile.csv`

Generated summary for the committed samples: `artifacts/runtime/runtime_summary.json`

## Limitations

Runtime profile data is only valid for the firmware build, backend, workload,
and capture duration that produced the CSVs. It is not timing closure, leak
proof, stack-safety proof under all paths, or load validation.
