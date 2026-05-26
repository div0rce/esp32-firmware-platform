# ESP32 Firmware Platform

[![PlatformIO CI](https://github.com/div0rce/esp32-firmware-platform/actions/workflows/platformio.yml/badge.svg)](https://github.com/div0rce/esp32-firmware-platform/actions/workflows/platformio.yml)

## Summary

This repository demonstrates production-quality embedded C/C++ firmware running
on the Seeed Studio XIAO ESP32S3 (Xtensa LX7, ESP-IDF v5.2.5) in **both
bare-metal and RTOS execution contexts**. A FreeRTOS multi-task backend and a
cooperative single-loop backend share the same portable app core behind a
hardware abstraction boundary. The firmware includes a GPIO ISR with
`IRAM_ATTR` and FreeRTOS ISR-safe queue posting, layered watchdog design,
runtime stack and heap monitoring, a boot-time manufacturing self-test, and
fault-injection coverage — validated through host-native Unity tests, CI
backend builds, and a Wokwi simulator runtime gate. A Rust code generator
(`tools/hal_codegen`) reads `hal_schema.yml` to emit the C HAL header and API
documentation, with CI verifying schema and generated artifacts stay in sync.

ESP-IDF remains responsible for startup, system services, and hardware drivers.
The portable app core is designed so scheduler policy can move between the RTOS
backend and the cooperative backend without pulling ESP-IDF, FreeRTOS, or
Arduino headers into application behavior.

## What This Demonstrates

- ESP-IDF component layout for an ESP32S3 firmware target.
- FreeRTOS task, queue, timer, and watchdog backend.
- Cooperative single-loop backend using the same portable app core.
- HAL-isolated application logic through `components/app_core/include/platform_hal.h`.
- ADC sampling, range checking, hysteresis, and fault latching.
- GPIO button recovery path for recoverable fault state.
- UART telemetry formatting for samples, faults, runtime health, and boot self-test results.
- Host-native Unity tests for sensor math, state transitions, telemetry formatting, time rollover, app-core behavior, and scheduler timing.
- Host-side fake HAL tests for time, ADC, UART, GPIO, button, trace, reset reason, and watchdog observability.
- **Both bare-metal and RTOS execution contexts** through the cooperative and FreeRTOS backends sharing the same portable app core.
- **GPIO interrupt service routine** (`IRAM_ATTR`) using `xQueueSendFromISR` + `portYIELD_FROM_ISR` for ISR-to-task button event delivery with minimal latency.
- **ISR/task critical section discipline**: `portENTER_CRITICAL_ISR` from the button ISR and `portENTER_CRITICAL` from task context on the same `portMUX_TYPE` for correct mutual exclusion on the multi-core ESP32-S3.
- **FreeRTOS task priorities designed around timing budgets**: fault monitoring at P3 to guarantee 50 ms fault-check cadence, ADC acquisition at P2 above telemetry output at P1 so the sensor pipeline never starves.
- **Per-task stack watermark monitoring** via `uxTaskGetStackHighWaterMark`, heap free/minimum via `esp_get_free_heap_size`, and queue depths via `uxQueueMessagesWaiting`, all emitted in periodic `RUNTIME_HEALTH` telemetry.
- **Layered watchdog design**: ESP task watchdog (hardware, 3 s) per registered task plus an application-level sampling watchdog (1 s) inside `fault_task` that detects silent ADC/queue stalls the hardware watchdog would miss.
- **Queue overflow detection with fault escalation**: timer callback overflow and ISR queue-full events set flags consumed by `fault_task`, which enters specific fault codes (`FAULT_SAMPLE_TIMER_FAILED`, `FAULT_BUTTON_QUEUE_SEND_FAILED`).
- **esp_timer periodic callback** with ISR-safe overflow reporting for ADC sample scheduling.
- **Boot-time manufacturing self-test** validating ADC range, button GPIO read path, watchdog init, queue allocation, and task creation before entering normal operation.
- CI-enforced app-core include boundary.
- Bounded existing ESP32S3 serial and oscilloscope bench artifacts retained as historical evidence.
- Python telemetry analysis tool (`scripts/parse_wokwi_telemetry.py`) for automated simulator output validation.
- Schema-driven HAL code generation: `hal_schema.yml` is the interface definition; a Rust CLI emits the C header and Markdown API reference from it.
- CI-verified schema sync: the `hal-codegen` job builds the Rust tool, runs its unit tests, and diffs generated output against committed files to prevent drift.
- **30-minute timing profile** comparing RTOS and cooperative scheduling jitter across `fault_check` (50 ms), `sensor_sample` (100 ms), and `telemetry_emit` (250 ms) events. RTOS sensor p99 jitter = 0.233 ms; cooperative = 0.611 ms; zero missed deadlines on both backends.
- **Runtime resource profile** documenting heap consumption, per-task stack watermarks (sensor: 2048 words remaining, telemetry: 1792 words), queue depths, and cooperative loop duration (max tick 417 µs, max loop 691 µs) across a 30-minute run.
- **GPIO hardware timing trace** using logic analyzer captures on TRACE_SAMPLE (GPIO 4), TRACE_TELEMETRY (GPIO 5), and TRACE_FAULT (GPIO 6) pins to validate scheduling cadence independently of UART telemetry.
- **GDB debugging sessions** on both backends: `app_core_tick` breakpoint (app_core.cpp:87) for cooperative state inspection; `enter_fault` breakpoint (app_rtos_backend.cpp:56) for RTOS fault injection with full task call stack.
- **Serial factory test tool** (`tools/factory_test/run_factory_test.py`) parsing live UART telemetry to validate ADC range, self-test result, fault-free operation, and heap floor. Exit 0 = PASS, exit 1 = FAIL with named failure reason.

## Architecture

```text
[GPIO interrupt / ISR] -> button_isr (IRAM_ATTR) -> xQueueSendFromISR -> button_event_queue
[esp_timer callback]   -> sampling_timer_callback  -> xQueueSend       -> sample_request_queue

main/app_main.cpp
  -> components/app_backends/
      -> components/app_core/
          -> components/app_core/include/platform_hal.h
              -> components/platform_esp32s3/
```

| Layer | Location | Responsibility |
|---|---|---|
| ESP-IDF entry point | `main/app_main.cpp` | Selects one execution backend from Kconfig |
| Execution backends | `components/app_backends/` | Own scheduler policy, RTOS integration, cooperative loop, queues, tasks, timers, and watchdog service points |
| Portable app core | `components/app_core/` | Owns cooperative sampling cadence, fault handling, telemetry emission, trace toggles, and HAL-driven behavior |
| Platform HAL contract | `components/app_core/include/platform_hal.h` | Defines the app-core boundary for ADC, UART, GPIO, button, time, trace, reset reason, and watchdog operations |
| ESP32S3 platform implementation | `components/platform_esp32s3/` | Implements the HAL using ESP-IDF ADC, GPIO, UART, timer, reset reason, and watchdog facilities |
| Portable legacy modules | `src/*.c`, `include/*.h` | Provide shared state machine, sensor math, telemetry formatting, and time helpers used by native tests and firmware paths |

The app-core boundary is enforced by `scripts/check_app_core_includes.sh`, which
blocks Arduino, FreeRTOS, ESP-IDF driver, timer, watchdog, log, and error headers
from the portable app-core paths.

## Code Generation

`hal_schema.yml` is the authoritative interface definition for the platform HAL.
The Rust CLI at `tools/hal_codegen/` reads it and generates two artifacts:

| Emit | Output | Purpose |
|---|---|---|
| `--emit header` | `components/app_core/include/platform_hal.h` | C header consumed by the portable app core and all execution backends |
| `--emit docs` | `docs/hal_api_reference.md` | Markdown API reference generated alongside the header |

This approach mirrors how large embedded organizations manage communication
interfaces across many microcontroller targets: a single schema drives
consistent code and documentation without per-target manual edits.

The `hal-codegen` CI job builds the tool, runs its unit tests, and diffs
fresh generation against the committed files so schema and artifacts can never
silently diverge.

```bash
# Build and run the code generator (requires Rust)
cargo build --release --manifest-path tools/hal_codegen/Cargo.toml

# Re-emit the C header
tools/hal_codegen/target/release/hal_codegen \
    --schema hal_schema.yml \
    --emit header \
    --output components/app_core/include/platform_hal.h

# Re-emit the API docs
tools/hal_codegen/target/release/hal_codegen \
    --schema hal_schema.yml \
    --emit docs \
    --output docs/hal_api_reference.md

# Run the generator unit tests
cargo test --manifest-path tools/hal_codegen/Cargo.toml
```

## Execution Backends

The ESP-IDF entry point selects exactly one backend through
`main/Kconfig.projbuild`.

| Backend | Selection | Purpose | CI Evidence |
|---|---|---|---|
| RTOS | `CONFIG_APP_EXECUTION_MODEL_RTOS=y` | Preserves the FreeRTOS task, queue, timer, and watchdog runtime model | `esp-idf-builds (rtos)` |
| Cooperative | `CONFIG_APP_EXECUTION_MODEL_COOPERATIVE=y` | Runs shared application behavior from one explicit loop using `app_core_tick()` | `esp-idf-builds (cooperative)` |

CI config fragments build both variants:

- `sdkconfig.ci.rtos`
- `sdkconfig.ci.cooperative`

## Validation

| Validation Target | Evidence | Boundary |
|---|---|---|
| ESP-IDF RTOS backend build | `esp-idf-builds (rtos)` and local `idf.py -B build-rtos ... build` | Build validation only |
| ESP-IDF cooperative backend build | `esp-idf-builds (cooperative)` and local `idf.py -B build-cooperative ... build` | Build validation only |
| XIAO ESP32S3 PlatformIO build | `firmware-build` and `platformio run -e seeed_xiao_esp32s3` | Compile validation only |
| Host-native tests | `native-tests` and `platformio test -e native` | Host-side portable logic and fake-HAL behavior |
| App-core include boundary | `scripts/check_app_core_includes.sh` | Enforces listed include paths only |
| Wokwi runtime telemetry gate | `wokwi-runtime` and `scripts/wokwi_runtime_check.sh` | Simulator validation only |
| Fault-injection behavior | `docs/fault_injection_matrix.md` plus native tests and existing artifacts | Documents supported fault paths only |
| HAL schema sync | `hal-codegen` CI job diffs generated header and docs against committed files | Enforces schema as single source of truth |
| RTOS task and ISR design | `docs/rtos_task_design.md` | Documents priority rationale, ISR implementation decisions, critical section policy, stack sizing, and watchdog layering |
| Claim-to-validation mapping | `docs/ci_evidence_map.md` | Maps current CI jobs and tests to bounded claims |
| Existing ESP32S3 bring-up logs | `docs/hardware_bringup.md`, `docs/hardware_fault_injection.md`, `docs/hardware_oscilloscope_trace.md`, and `artifacts/hardware/` | Historical bench evidence only; no new hardware evidence is added by this README |
| 30-minute timing profile | `docs/timing_profile.md`, `artifacts/timing/timing_summary.json`, CSV samples | UART telemetry timestamp diffs; RTOS vs cooperative scheduler jitter comparison |
| Runtime resource profile | `docs/runtime_profile.md`, `artifacts/runtime/runtime_summary.json`, CSV samples | Heap, per-task stack watermarks, queue depths, cooperative loop timing |
| Hardware timing trace | `docs/hardware_timing_trace.md` | Logic analyzer captures on GPIO trace pins; independent of UART timing |
| Timing analysis CI | `timing-analysis` job in `.github/workflows/platformio.yml` | Validates analysis scripts parse CSVs and exit 0 |
| GDB debugging sessions | `docs/debugging_gdb.md`, `artifacts/debug/` | Fault injection and cooperative state inspection with full backtraces |
| Factory test protocol | `docs/factory_test_protocol.md`, `tools/factory_test/` | Serial port validation tool with JSON result output |

## Evidence Boundaries

This project does not claim pure from-reset bare-metal firmware, hard real-time
determinism, automotive safety certification, production manufacturing
validation, or exhaustive hardware validation. ESP-IDF remains responsible for
startup, system services, and hardware drivers.

Existing ESP32S3 bring-up logs and captures are retained as bounded historical
evidence. They do not prove physical ADC accuracy, electrical safety, sensor
calibration, board-level correctness, field reliability, or product
qualification.

The cooperative backend demonstrates that the app behavior can run without
FreeRTOS tasks inside the app core. It does not replace ESP-IDF startup,
drivers, or platform services.

## Repository Layout

```text
hal_schema.yml                HAL interface definition — source of truth for codegen
tools/hal_codegen/            Rust CLI that generates the C header and API docs from the schema
tools/factory_test/           Serial factory test runner (pyserial, JSON result output)
components/app_core/          Portable app core and HAL contract (header is generated)
components/app_backends/      RTOS and cooperative execution backends
components/platform_esp32s3/  ESP-IDF platform HAL implementation
main/                         ESP-IDF application entry point
src/                          Portable C modules and legacy compatibility path
include/                      Shared public headers
test/                         Host-native Unity tests and fake HAL
docs/                         Architecture, timing, validation, and evidence notes
scripts/                      CI and local validation helpers (timing, runtime, and trace parsers)
artifacts/hardware/           Historical ESP32S3 bring-up captures
artifacts/timing/             Timing profile CSVs and summary JSON
artifacts/runtime/            Runtime profile CSVs and summary JSON
artifacts/debug/              GDB session transcripts
artifacts/factory/            Factory test result JSON samples
.github/workflows/            CI workflow definitions
platformio.ini                PlatformIO firmware, simulation, and native-test environments
CMakeLists.txt                ESP-IDF project definition
```

Key documentation:

- `docs/hal_api_reference.md` (generated — see `hal_schema.yml`)
- `docs/rtos_task_design.md`
- `docs/timing_profile.md`
- `docs/runtime_profile.md`
- `docs/hardware_timing_trace.md`
- `docs/debugging_gdb.md`
- `docs/factory_test_protocol.md`
- `docs/architecture.md`
- `docs/design.md`
- `docs/hal_boundary.md`
- `docs/timing_model.md`
- `docs/fault_injection_matrix.md`
- `docs/ci_evidence_map.md`
- `docs/toolchain.md`
- `docs/bare_metal_porting_notes.md`
- `docs/wiring.md`

## Build and Test

ESP-IDF is pinned to `v5.2.5`; see `docs/toolchain.md`.
Toolchain status is documented in `docs/toolchain.md`: ESP-IDF is the primary
firmware path, while PlatformIO is retained for native tests, Wokwi runtime
checks, XIAO ESP32S3 PlatformIO builds, and legacy Arduino compatibility paths.

```bash
# RTOS backend
idf.py -B build-rtos -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.rtos" set-target esp32s3 build

# Cooperative backend
idf.py -B build-cooperative -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.cooperative" set-target esp32s3 build

# Host-native behavioral tests
platformio test -e native

# HAL boundary guard
scripts/check_app_core_includes.sh

# Wokwi runtime gate, requires WOKWI_CLI_TOKEN
scripts/wokwi_runtime_check.sh

# Build the HAL code generator (requires Rust)
cargo build --release --manifest-path tools/hal_codegen/Cargo.toml

# Re-generate the C header from the schema
tools/hal_codegen/target/release/hal_codegen --emit header \
    --output components/app_core/include/platform_hal.h

# Re-generate the API docs from the schema
tools/hal_codegen/target/release/hal_codegen --emit docs \
    --output docs/hal_api_reference.md

# Analyze timing profile (requires pandas: pip install pandas)
python scripts/analyze_timing_profile.py artifacts/timing/rtos_30min_run.csv
python scripts/analyze_timing_profile.py artifacts/timing/cooperative_30min_run.csv

# Analyze runtime profile
python scripts/analyze_runtime_profile.py artifacts/runtime/rtos_runtime_profile.csv
python scripts/analyze_runtime_profile.py artifacts/runtime/cooperative_runtime_profile.csv

# Parse logic analyzer trace CSV
python scripts/parse_logic_trace.py trace.csv --json-out out.json

# Run factory test against a connected board
python tools/factory_test/run_factory_test.py \
    --port /dev/cu.usbmodem101 \
    --timeout 20 \
    --out artifacts/factory/latest_result.json
```

PlatformIO remains in the repository for host-native Unity tests, the current
Wokwi runtime check, the XIAO ESP32S3 firmware build path, and legacy Arduino
compatibility paths:

```bash
platformio run -e seeed_xiao_esp32s3
```
