# Stress and Load Validation

## Purpose

This document defines the stress/load validation path for exercising degraded
firmware behavior under controlled software load. It is a plan and evidence
structure, not a claim that every scenario has already been measured.

The existing opt-in stress firmware variant is documented in
`docs/stress_mode.md`. That build path should be used for fault-path pressure
testing while keeping the default `seeed_xiao_esp32s3` firmware behavior
unchanged.

## Scenarios

| Scenario | Injection method | Expected observation |
|---|---|---|
| UART-heavy telemetry | Build a stress variant that emits telemetry at a higher rate or adds larger payloads | Telemetry task remains alive; queue depth and telemetry counters expose backlog pressure |
| Button interrupt burst | Inject repeated button-style recovery events or generate rapid GPIO edges during a bench run | Recovery path handles bursts without watchdog resets; dropped or failed queue sends are observable |
| ADC fault flapping near threshold | Drive ADC samples across the low/high threshold boundary or use the forced ADC fault window in stress mode | Fault state transitions remain explicit; hysteresis prevents uncontrolled state churn where configured |
| Artificial telemetry delay | Enable `STRESS_TELEMETRY_DELAY_MS` or an equivalent compile-time delay in the UART owner path | Queue depth increases are observable; watchdog and liveness counters continue to move |
| Queue saturation attempt | Reduce queue capacity in a stress-only build or inject send-failure flags | Firmware reports queue-send failure fault paths instead of silently dropping critical events |
| Cooperative backend long tick/blocking simulation | Add a test-only long tick delay or host-native blocking simulation around `app_core_tick()` | Missed deadline and max loop-time metrics expose cooperative-loop sensitivity |

## Metrics

| Metric | Purpose |
|---|---|
| missed deadline count | Detect timing failure under load |
| watchdog reset count | Detect unrecovered blocking/fault behavior |
| queue depth / overflow count | Detect backpressure and saturation |
| p95/p99 jitter | Quantify degraded timing behavior |
| max observed loop time | Bound cooperative-loop delay |
| min free heap | Track memory pressure |
| stack high-water mark | Track stack margin |

## Expected Failure Boundaries

Stress/load validation is expected to surface controlled degradation rather than
hide it. Acceptable outcomes include explicit queue-send failure telemetry,
bounded fault-state transitions, visible missed-deadline counters, and continued
watchdog/liveness reporting.

Unacceptable outcomes include silent queue drops, a stalled telemetry stream,
task watchdog resets in scenarios not intended to test watchdog recovery, or
documentation that treats stress-mode output as product-level timing proof.

## How to Run

Baseline build and host checks:

```bash
platformio test -e native
scripts/check_app_core_includes.sh
```

Build the existing stress firmware variant:

```bash
pio run -e seeed_xiao_esp32s3_stress
```

Optional bench execution, if hardware is available outside this plan:

```bash
pio run -e seeed_xiao_esp32s3_stress -t upload
pio device monitor
```

Capture runtime health telemetry and parse it into a profile only when the
captured rows are real measurements. Use `docs/runtime_profile.md` and
`scripts/analyze_runtime_profile.py` for the runtime-profile evidence path.

## Current Status

The repository contains a stress-mode firmware build path and runtime-health
telemetry fields that can support this validation. This document does not add
new measured stress/load results. Any future measured result should commit the
raw or summarized capture artifacts and state the exact firmware build,
scenario, duration, and input conditions.

## Limitations

This validation is intended to expose firmware behavior under controlled load.
It is not product-level timing closure, hardware-in-the-loop validation, or
safety analysis.
