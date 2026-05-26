# GDB Debugging Evidence

## Purpose

This document defines the debugger evidence path for inspecting firmware state
with GDB. It separates repeatable setup and breakpoint guidance from measured
observations, which must come from an actual debug session transcript.

## Debug Target

- Target: ESP32S3 firmware built by ESP-IDF.
- RTOS build: `build-rtos/esp32_firmware_platform.elf`.
- Cooperative build: `build-cooperative/esp32_firmware_platform.elf`.
- Existing bounded historical transcripts are documented in
  `docs/debugging_gdb.md` and stored under `artifacts/debug/`.

## Setup

```bash
idf.py -B build-rtos -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.rtos" set-target esp32s3 build
idf.py -B build-rtos gdb

idf.py -B build-cooperative -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.cooperative" set-target esp32s3 build
idf.py -B build-cooperative gdb
```

## Breakpoints

| Breakpoint | Purpose |
|---|---|
| `app_core_init` | Verify initial app-core state setup |
| `app_core_tick` | Inspect cooperative tick behavior |
| `enter_fault` | Inspect transition into fault state in the RTOS backend |
| `telemetry_print_sample` | Inspect runtime telemetry path |
| `button_isr` | Inspect interrupt-to-queue boundary when symbols and halt behavior allow it |
| `sampling_timer_callback` | Inspect timer-to-sample-request boundary |

Some functions are in anonymous namespaces or marked `static`; exact breakpoint
syntax can vary by compiler symbols. Use file-and-line breakpoints when a plain
function breakpoint does not resolve.

## Variables to Inspect

- `AppCoreContext` fields in `components/app_core/src/app_core.cpp`.
- `FaultCode` argument passed to `enter_fault`.
- Queue handles and task handles in `components/app_backends/src/app_rtos_backend.cpp`.
- ADC raw and millivolt fields in `SensorSample`.
- App state and active fault in `src/app_state.cpp`.

## Expected Observations

- `app_core_init` initializes the app core into idle/no-fault state.
- `app_core_tick` advances sampling and telemetry behavior based on `now_ms`.
- `enter_fault` receives the expected fault code when ADC range or queue/timer
  failure paths trip.
- Telemetry functions format current sample/fault fields rather than mutating
  scheduler state.
- ISR-adjacent paths enqueue work or set flags instead of running application
  recovery logic directly in interrupt context.

## Current Status

This file is a debugger evidence path. It does not add a new measured GDB
session. Historical transcripts already committed under `artifacts/debug/` are
bounded evidence for the sessions they describe.

## Limitations

Halting firmware can perturb watchdog and timing behavior. A GDB breakpoint
transcript is useful for control-flow and state inspection, but it is not timing
validation, runtime stability validation, or proof of behavior under all load
conditions.

## Follow-Up Work

- Capture a fresh cooperative `app_core_tick` session after any app-core
  scheduler changes.
- Capture a fault-path session after any fault-state refactor.
- Add notes for any watchdog settings changed during debug.
- Keep raw transcripts under `artifacts/debug/` and summarize observations in
  `artifacts/debug/gdb_observations.md`.
