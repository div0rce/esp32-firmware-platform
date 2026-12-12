# Timing Notes

## Configured Values

| Parameter | Value |
|---|---:|
| Sample period | 100 ms |
| Cooperative loop sleep | 1 ms |
| Telemetry receive timeout | 250 ms |
| Fault task period | 50 ms |
| Button debounce | 200 ms |
| Application watchdog timeout | 1000 ms |
| ESP task watchdog timeout | 3 s |
| UART baud rate | 115200 |

## Observations

Current evidence includes selected GPIO trace timing from real hardware in `docs/hardware_oscilloscope_trace.md`.

The repository does not claim timing closure, worst-case interrupt latency, deterministic hard real-time behavior under all ESP-IDF system conditions, or logic-analyzer coverage.

## Pending Or Deferred

- Logic analyzer trace: a 1-second recorded capture exists (`docs/logic_analyzer_trace.md`); its provenance should be confirmed by the author.
- JTAG timing/debug evidence: unavailable with current hardware.
- Physical long-run stability: explicitly deferred.

## Timing Sample CSVs

`artifacts/timing/rtos_sample_2s.csv` and
`artifacts/timing/cooperative_sample_2s.csv` are 2-second telemetry samples
(69 rows each). They exist so that `scripts/analyze_timing_profile.py` runs
against committed input in the `timing-analysis` CI job:

```bash
python scripts/analyze_timing_profile.py artifacts/timing/rtos_sample_2s.csv
python scripts/analyze_timing_profile.py artifacts/timing/cooperative_sample_2s.csv
```

They are too short to support percentile, missed-deadline, or watchdog claims,
and their capture conditions are not recorded in the repository, so their
provenance should be confirmed by the author before they are cited. An earlier
30-minute summary was removed because its raw log was never committed and its
reported percentiles exceeded its reported maxima.
