<p align="center"><img src="docs/readme/banner.svg" alt="ESP32 Firmware Platform" width="100%"></p>

[![PlatformIO CI](https://github.com/div0rce/esp32-firmware-platform/actions/workflows/platformio.yml/badge.svg)](https://github.com/div0rce/esp32-firmware-platform/actions/workflows/platformio.yml)

ESP-IDF firmware for a fault-monitored sensor node on the Seeed Studio XIAO ESP32S3. Two execution backends, FreeRTOS tasks or a cooperative loop, are selected by Kconfig and share portable C modules (telemetry formatting, sensor math, timing) on top of a C HAL generated from a YAML schema.

**The hard problem:** firmware logic is usually welded to its RTOS and vendor SDK, so it cannot be tested without the board and cannot move to another scheduler. This repo keeps the cooperative app core (sampling cadence, fault handling, telemetry emission) and the shared formatting and math modules free of FreeRTOS, ESP-IDF and Arduino headers, then proves the app-core boundary with a CI include check and host tests against a fake HAL.

## How it works

<p align="center"><img src="docs/readme/how-it-works.svg" alt="Animated diagram, step by step: 1. A button press fires an interrupt. 2. The ISR drops an event in a queue and returns. 3. A FreeRTOS task picks it up and runs the logic. 4. Every hardware call goes through an 11-function HAL. 5. On the board: the ESP32 HAL. On a laptop: a fake. 6. If samples go stale, the watchdog raises a fault." width="720"></p>

<p align="center"><img src="artifacts/hardware/oscilloscope_trace_midpoint.png" alt="Oscilloscope screen: the sample task trace pin pulses every two divisions at 50 ms per division, so every 100 ms." width="640"></p>

<p align="center"><sub>The firmware on the board, on a Rigol DS1054Z at 50 ms per division. The top trace is the sample task: one pulse every 100 ms. One bench capture, not a timing test.</sub></p>

## Highlights

- **Generated HAL.** 11 HAL functions and 3 enums are defined in [`hal_schema.yml`](hal_schema.yml). A Rust CLI ([`tools/hal_codegen/`](tools/hal_codegen/)) generates the C header and API reference, and CI fails if either drifts from the schema. The firmware itself is C and C++.
- **Two execution backends, shared modules.** A FreeRTOS backend (4 tasks, 3 queues, GPIO ISR, `esp_timer` sampling timer, task watchdog) and a cooperative `app_core_tick()` loop are selected by Kconfig. Both share the portable C modules; only the cooperative backend runs through `app_core`, which is what the host tests exercise. Both build in CI.
- **Tested off-target.** 53 host-native Unity test cases across 9 suites run on the build machine, with a fake HAL standing in for the board. An 11-path [fault-injection matrix](docs/fault_injection_matrix.md) maps each fault (ADC out of range, queue send failure, stale-sample watchdog timeout, and others) to its injection method and evidence.
- **6 CI jobs.** ESP-IDF builds of both backends, PlatformIO firmware build, native tests, a Wokwi simulator run that validates telemetry, HAL codegen sync, and analysis-script checks. CI has no hardware in the loop.

```mermaid
flowchart TD
    entry["main/app_main.cpp<br/>Kconfig selects one backend"]
    rtos["RTOS backend<br/>FreeRTOS tasks, queues, timer, watchdog"]
    coop["Cooperative backend<br/>app_core_tick() loop"]
    core["Portable app core<br/>sampling, fault handling, telemetry<br/>no vendor or RTOS headers"]
    shared["Shared portable C modules<br/>telemetry format, sensor math, timing"]
    hal["platform_hal.h<br/>11 functions, generated from hal_schema.yml"]
    esp["ESP32S3 platform implementation<br/>ESP-IDF ADC, UART, GPIO, watchdog"]
    fake["Fake HAL<br/>host-native Unity tests"]
    entry --> rtos
    entry --> coop
    rtos --> shared
    rtos --> hal
    coop --> core
    core --> shared
    core --> hal
    hal --> esp
    hal --> fake
```

## Quick Start

Host tests need only PlatformIO, no board:

```bash
platformio test -e native
```

Firmware builds need ESP-IDF `v5.2.5`:

```bash
# RTOS backend
idf.py -B build-rtos -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.rtos" set-target esp32s3 build

# Cooperative backend
idf.py -B build-cooperative -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.cooperative" set-target esp32s3 build
```

## Status

Complete as a portfolio project. Verified by CI: both backend builds, host tests, simulator run, and codegen sync. Verified on a physical board only by short bench captures (serial bring-up, ADC fault injection, GPIO trace pins). Long-run stability testing on hardware is deferred. This is ESP-IDF firmware, not from-reset bare metal, and it is not safety-critical or production-validated. See [Evidence and Limitations](#evidence-and-limitations).

## What It Does

The firmware samples an ADC input every 100 ms, classifies range faults every 50 ms, reports UART telemetry every 250 ms, handles button-driven recovery, and services watchdog paths (periods are configured in `include/app_config.h`).

- Board: Seeed Studio XIAO ESP32S3
- Primary firmware stack: ESP-IDF `v5.2.5`
- Compatibility/test stack: PlatformIO native tests, Wokwi runtime check, and
  legacy Arduino-compatible firmware environments
- Sensor input: potentiometer-driven ADC input
- User I/O: button input, status LED output, USB serial telemetry

## Architecture

| Layer | Location | Responsibility |
|---|---|---|
| ESP-IDF entry point | `main/app_main.cpp` | Selects one execution backend from Kconfig |
| Execution backends | `components/app_backends/` | Own scheduler policy, RTOS integration, queues, timers, and watchdog service points |
| Portable app core | `components/app_core/` | Owns sampling cadence, fault handling, telemetry emission, trace toggles, and HAL-driven behavior |
| Platform HAL contract | `components/app_core/include/platform_hal.h` | Defines the app-core boundary for ADC, UART, GPIO, button, time, trace, reset reason, and watchdog operations |
| ESP32S3 platform implementation | `components/platform_esp32s3/` | Implements the HAL using ESP-IDF facilities |
| Shared portable modules | `src/*.c`, `include/*.h` | Provide state machine, sensor math, telemetry formatting, and time helpers |

The app-core boundary is enforced by `scripts/check_app_core_includes.sh`, which
blocks Arduino, FreeRTOS, ESP-IDF driver, timer, watchdog, log, and error headers
from the portable app-core paths. It runs in three CI jobs.

`hal_schema.yml` is the source for the generated HAL header and API reference.
The generator lives in `tools/hal_codegen/`, and CI verifies generated artifacts
stay in sync with the schema.

## Build

The ESP-IDF commands are in [Quick Start](#quick-start). The PlatformIO path builds the legacy Arduino-compatible firmware:

```bash
platformio run -e seeed_xiao_esp32s3
```

ESP-IDF is the primary firmware path. PlatformIO remains for host-native Unity
tests, the Wokwi runtime check, XIAO ESP32S3 PlatformIO builds, and legacy
Arduino compatibility paths. See `docs/toolchain.md`.

## Test

```bash
# Host-native behavioral tests
platformio test -e native

# App-core include boundary
scripts/check_app_core_includes.sh

# Wokwi runtime gate, requires WOKWI_CLI_TOKEN and wokwi-cli
# (simulates the PlatformIO esp32dev build)
scripts/wokwi_runtime_check.sh

# HAL schema/codegen checks
cargo test --manifest-path tools/hal_codegen/Cargo.toml
cargo build --release --manifest-path tools/hal_codegen/Cargo.toml
```

Current CI covers ESP-IDF backend builds, PlatformIO firmware build, native
tests, Wokwi runtime telemetry validation, HAL code generation, and a job that
runs the analysis scripts over committed sample CSVs. CI proves builds, host
tests, and simulator runs only. See `docs/ci_evidence_map.md` for the
claim-to-validation map.

## Runtime Behavior

The firmware reports CSV-like UART telemetry for sample state, ADC raw value,
converted millivolts, and active fault code. The app core latches ADC range
faults, clears recoverable faults through the button path, toggles trace points,
and services watchdog bookkeeping through the platform HAL.

The RTOS backend uses FreeRTOS tasks, queues, timers, and watchdog service
points. The cooperative backend runs the shared app behavior through explicit
`app_core_tick()` calls without moving scheduler-specific headers into the app
core.

## Timing Evidence

One recorded capture of the firmware's GPIO trace pins is committed
(`artifacts/hardware/logic_analyzer_trace.csv`, summarized in
`artifacts/hardware/logic_analyzer_trace_summary.json`, procedure in
`docs/logic_analyzer_trace.md`). Recorded conditions: RTOS backend, XIAO
ESP32S3, 24 MHz sample rate, 1.0 s window, potentiometer near midpoint, no fault
injected.

| Trace | Target period | Edges | Mean interval | Worst jitter |
|---|---:|---:|---:|---:|
| Sample | 100 ms | 10 | 100.008 ms | 0.142 ms |
| Fault check | 50 ms | 20 | 50.002 ms | 0.108 ms |
| Telemetry | 250 ms | 4 | 250.043 ms | 0.183 ms |

This is a one-second window with 4 to 20 edges per signal. It shows the
configured periods on one board in one normal-state run. It is not a jitter
distribution, a worst-case bound, or a real-time guarantee, and it does not
cover the cooperative backend.

A 10-second runtime sample per backend (heap, stack high-water marks, queue
depth) is in `artifacts/runtime/` and described in `docs/runtime_profile.md`.

**Not claimed: long-run timing.** The CSVs under `artifacts/timing/` are
2-second samples that exercise the analysis script in CI. No long-run timing
result is claimed; physical long-run stability testing is deferred (see
`docs/timing_notes.md`).

Related notes: `docs/timing_model.md`, `docs/hardware_timing_trace.md`,
`docs/hardware_oscilloscope_trace.md`.

## Repository Layout

```text
hal_schema.yml                HAL interface definition for codegen
tools/hal_codegen/            Rust CLI that generates the C HAL header and API docs
tools/factory_test/           Serial factory test runner
components/app_core/          Portable app core and HAL contract
components/app_backends/      RTOS and cooperative execution backends
components/platform_esp32s3/  ESP-IDF platform HAL implementation
main/                         ESP-IDF application entry point
src/                          Portable C modules and legacy compatibility path
include/                      Shared public headers
test/                         Host-native Unity tests and fake HAL
docs/                         Architecture, validation, timing, and evidence notes
scripts/                      CI and local validation helpers
artifacts/                    Historical captures, timing samples, and debug artifacts
.github/workflows/            CI workflow definitions
platformio.ini                PlatformIO firmware, simulation, and native-test environments
CMakeLists.txt                ESP-IDF project definition
```

Key docs:

- `docs/architecture.md`
- `docs/hal_api_reference.md`
- `docs/rtos_task_design.md`
- `docs/fault_injection_matrix.md`
- `docs/ci_evidence_map.md`
- `docs/evidence_map.md`
- `docs/toolchain.md`
- `docs/bare_metal_porting_notes.md`

## Evidence and Limitations

This project uses ESP-IDF on ESP32S3. It is not pure from-reset bare-metal
firmware, not automotive-certified firmware, not a safety-critical system, and
not production manufacturing validation. The repo is intended to demonstrate
embedded architecture, RTOS/cooperative execution tradeoffs, HAL isolation,
and off-target testing on a constrained microcontroller platform.

Existing ESP32S3 bring-up logs and captures are retained as bounded historical
evidence. They do not prove physical ADC accuracy, electrical safety, sensor
calibration, board-level correctness, field reliability, or product
qualification.

`docs/validation_log.md` is an older snapshot: it reports 31 native tests (the
tree now has 53) and lists logic-analyzer hardware as unavailable, which
conflicts with `docs/logic_analyzer_trace.md`. Until those two documents are
reconciled, read the trace-pin capture as a recorded artifact with the stated
conditions, not as independently verified timing.

---

Built by Moustafa Nasr · [github.com/div0rce](https://github.com/div0rce) · [linkedin.com/in/mn801](https://www.linkedin.com/in/mn801)
