# Technical Defense Notes

## Purpose

This document is an interview-prep map for defending the firmware that is
actually in this repository. It is not a new validation artifact. Use it to
trace behavior from source files to runtime consequences and to identify what
still needs stronger evidence.

## ISR to Task Path

The physical button path starts in `src/button.cpp`. `button_isr()` is marked
`IRAM_ATTR`, reads the current FreeRTOS tick from ISR context, packages a
`ButtonEvent`, and posts it to `button_event_queue` with `xQueueSendFromISR`.
If the queue accepts the event and wakes a higher-priority task, the ISR calls
`portYIELD_FROM_ISR`.

The event is consumed by `button_task()` in
`components/app_backends/src/app_rtos_backend.cpp`. That task debounces events
with `BUTTON_DEBOUNCE_MS` and clears a recoverable fault only when the app state
is `SYSTEM_STATE_FAULT`.

## RTOS Backend Walkthrough

The RTOS backend owns queues, tasks, timer integration, and watchdog service
points in `components/app_backends/src/app_rtos_backend.cpp`.

- `sample_request_queue` receives periodic `SampleRequest` values from
  `src/sampling_timer.cpp`.
- `sensor_task()` reads ADC samples, classifies sample faults, records runtime
  health, and forwards samples to `sensor_sample_queue`.
- `telemetry_task()` owns UART telemetry and periodic runtime-health output.
- `button_task()` consumes ISR-posted button events.
- `fault_task()` checks queue/timer overflow flags, stale sample age, app fault
  state, status LED output, trace output, and watchdog service.

The backend keeps app behavior outside the ISR and outside platform-specific
code. It uses FreeRTOS for execution policy and the shared portable modules for
state, sensor math, telemetry formatting, and time rollover helpers.

## Cooperative Backend Walkthrough

The cooperative backend lives in
`components/app_backends/src/app_cooperative_backend.cpp`. It initializes the
platform, initializes an `AppCoreContext`, then repeatedly:

1. reads `platform_time_now_ms()`;
2. sets `PLATFORM_TRACE_LOOP` high;
3. calls `app_core_tick()`;
4. sets `PLATFORM_TRACE_LOOP` low;
5. kicks the platform watchdog;
6. sleeps for 1 ms.

The scheduler policy is explicit and single-loop. If `app_core_tick()` or any
HAL call blocks, all cooperative progress is delayed.

## HAL Boundary

The portable app core depends on
`components/app_core/include/platform_hal.h`. It does not include ESP-IDF,
FreeRTOS, or Arduino headers. `scripts/check_app_core_includes.sh` enforces
that boundary.

The ESP32S3 implementation is under `components/platform_esp32s3/`. This lets
`components/app_core/src/app_core.cpp` be tested with the fake HAL in
`test/fakes/` while the same app behavior runs on ESP-IDF through the platform
HAL implementation.

## Fault State Machine

Fault classification starts with sensor math and range state in `src/sensor.cpp`
and `src/sensor_math.c`. The RTOS backend calls `enter_fault()` when a sample is
invalid or when queue/timer failure paths are detected. `enter_fault()` updates
global app state through `src/app_state.cpp`.

In the cooperative app core, `publish_sample()` in
`components/app_core/src/app_core.cpp` handles ADC read failure, moving-average
filtering, range-state update, fault latching, status LED state, and UART
telemetry through the HAL.

## Watchdog Strategy

The hardware task watchdog is initialized through `src/watchdog.cpp` with
`TASK_WATCHDOG_TIMEOUT_SECONDS`. The RTOS tasks register themselves and call
`watchdog_reset_current_task()` inside their loops.

The app also has a software stale-sample check in `fault_task()`. If the last
sample timestamp is older than `APP_WATCHDOG_TIMEOUT_MS`, the backend enters
`FAULT_WATCHDOG_TIMEOUT`. This catches application-level sample stalls that a
task watchdog may not identify precisely.

## Timing Profile Interpretation

Timing behavior is documented in `docs/timing_model.md`,
`docs/timing_notes.md`, and `docs/hardware_timing_trace.md`. The RTOS backend
separates sensor, telemetry, button, and fault work into tasks and queues. The
cooperative backend executes app behavior in one explicit loop, so jitter can
increase if a single tick path takes longer.

These docs should be read as bounded application-level timing evidence, not as
proof of deterministic system timing under every ESP-IDF condition.

## Queue and Backpressure Behavior

Queue pressure appears in three places:

- `sampling_timer_callback()` attempts to send to `sample_request_queue`; if it
  fails, `sampling_timer_consume_overflow()` later reports a timer overflow.
- `sensor_task()` sends completed samples to `sensor_sample_queue`; failure
  enters `FAULT_SENSOR_QUEUE_SEND_FAILED`.
- `button_isr()` sends to `button_event_queue`; failure sets an overflow flag
  consumed by `fault_task()`.

Telemetry runs in its own task. If telemetry is slow, samples can back up in
`sensor_sample_queue`; this should be defended as a backpressure path, not as a
guarantee that no samples can be dropped.

## Critical Sections and ISR Safety

The ISR overflow flag in `src/button.cpp` uses `portENTER_CRITICAL_ISR`.
Task-side consumption uses `portENTER_CRITICAL` around the same `portMUX_TYPE`.
The sampling timer overflow flag uses a similar critical section pattern.

Application state in `src/app_state.cpp` is protected by a FreeRTOS mutex,
which is appropriate for task context but not for ISR context. That is why the
button ISR posts a queue event instead of calling application logic directly.

## What Breaks If the Cooperative Loop Blocks

If the cooperative loop blocks, sampling cadence, telemetry cadence, button
recovery, trace toggles, and watchdog service all slip together. A 200 ms block
can skip the intended 100 ms sample cadence and delay recovery behavior. A
longer block can cause watchdog behavior depending on the platform watchdog
configuration and where the block occurs.

## What I Would Change Next

- Add explicit queue saturation counters for every queue.
- Add bounded stress tests that drive bursty button events and slow telemetry.
- Add a register-level GPIO HAL experiment without replacing ESP-IDF as the
  primary path.
- Add real debugger transcripts and logic-analyzer raw captures only when
  measured on the bench.
- Add longer runtime profiling focused on heap, stack high-water marks, and
  queue depth under controlled load.

## Questions I Should Be Able to Answer

1. Walk through the ISR-to-task path from GPIO edge to application recovery behavior.

- Short answer: `button_isr()` posts a `ButtonEvent` to `button_event_queue` with `xQueueSendFromISR`; `button_task()` receives it, debounces it, and clears a recoverable fault through `app_state_clear_fault()`.
- Code/files to inspect: `src/button.cpp`, `components/app_backends/src/app_rtos_backend.cpp`, `src/app_state.cpp`.
- Failure mode: Calling app logic directly in the ISR would mix ISR context with mutex-protected task code and could block or corrupt state.
- Better next step: Add a stress test that bursts button edges and verifies overflow flags and recovery latency.

2. Why use `xQueueSendFromISR` instead of calling application logic directly inside the ISR?

- Short answer: The ISR should do minimal, nonblocking work and hand off to task context where mutexes, debouncing, telemetry, and state transitions are safe.
- Code/files to inspect: `src/button.cpp`, `src/app_state.cpp`.
- Failure mode: Direct state mutation from ISR context can call APIs that are not ISR-safe and can break critical-section assumptions.
- Better next step: Document every ISR-safe API used and add an ISR burst test plan.

3. Where is `portYIELD_FROM_ISR` needed, and what breaks if it is omitted?

- Short answer: It is needed after `xQueueSendFromISR` when `higher_priority_task_woken` is true, so the scheduler can immediately run the unblocked task.
- Code/files to inspect: `src/button.cpp`.
- Failure mode: Omitting it can delay button recovery until the next scheduler tick, increasing ISR-to-task latency.
- Better next step: Capture button recovery latency with a trace pin when real logic-analyzer data is available.

4. Why would the RTOS backend be expected to show lower jitter than the cooperative backend?

- Short answer: RTOS tasks separate timing domains and let higher-priority work preempt lower-priority work, while the cooperative backend serializes work through one loop.
- Code/files to inspect: `components/app_backends/src/app_rtos_backend.cpp`, `components/app_backends/src/app_cooperative_backend.cpp`, `docs/timing_model.md`.
- Failure mode: A long cooperative tick delays all work, including sampling and recovery.
- Better next step: Add controlled load tests that compare jitter under UART delay and ADC fault flapping.

5. What happens if the cooperative loop blocks for 200 ms?

- Short answer: Sampling, telemetry, trace, button recovery, and watchdog service are all delayed because they share the same loop.
- Code/files to inspect: `components/app_backends/src/app_cooperative_backend.cpp`, `components/app_core/src/app_core.cpp`.
- Failure mode: The app can miss multiple intended sample periods and delay recovery from a fault.
- Better next step: Add a host-native cooperative blocking test or stress-mode scenario that records missed deadlines.

6. What are the failure modes if the telemetry queue saturates?

- Short answer: In the RTOS backend, sensor-to-telemetry queue send failure enters `FAULT_SENSOR_QUEUE_SEND_FAILED`; slow telemetry can also increase queue depth and backpressure.
- Code/files to inspect: `components/app_backends/src/app_rtos_backend.cpp`, `src/telemetry.cpp`.
- Failure mode: Samples can fail to enqueue, causing a fault instead of silently dropping data.
- Better next step: Add queue depth and overflow counters to runtime-health telemetry.

7. Why does the portable app core depend on `platform_hal.h` instead of ESP-IDF headers?

- Short answer: The HAL keeps app behavior portable and testable without ESP-IDF, FreeRTOS, or Arduino includes.
- Code/files to inspect: `components/app_core/include/platform_hal.h`, `components/app_core/src/app_core.cpp`, `scripts/check_app_core_includes.sh`.
- Failure mode: Pulling platform headers into app core would couple app behavior to one runtime and weaken host-native tests.
- Better next step: Keep the include-boundary check in CI and extend fake HAL tests as app behavior grows.

8. What is the difference between the hardware watchdog and software fault handling?

- Short answer: The ESP task watchdog detects tasks that stop servicing the watchdog; software fault handling detects application-level conditions like ADC range faults, queue failures, and stale samples.
- Code/files to inspect: `src/watchdog.cpp`, `components/app_backends/src/app_rtos_backend.cpp`, `src/fault_state.c`.
- Failure mode: A task can still run and service the hardware watchdog while the app has stopped receiving valid samples; the stale-sample fault covers that path.
- Better next step: Add runtime counters showing watchdog service and stale-sample checks over time.

9. Where can hidden dynamic allocation enter this codebase?

- Short answer: FreeRTOS queue/task creation, mutex creation, ESP-IDF driver setup, and C++/library code can allocate even when app logic avoids heap allocation.
- Code/files to inspect: `components/app_backends/src/app_rtos_backend.cpp`, `src/app_state.cpp`, `components/platform_esp32s3/`.
- Failure mode: Allocation failure during startup can prevent queues, tasks, or mutexes from being created.
- Better next step: Keep boot self-test coverage for allocation-related startup failures and document runtime allocation assumptions.

10. What would you measure before claiming this firmware is optimized?

- Short answer: Heap floor, stack high-water marks, queue depth, task runtime, p95/p99 jitter, missed deadlines, and watchdog resets under normal and stress load.
- Code/files to inspect: `docs/runtime_profile.md`, `docs/timing_notes.md`, `src/runtime_health.cpp`.
- Failure mode: A build can pass while still having poor stack margin or queue headroom under load.
- Better next step: Add repeatable stress-load profiling and keep measured claims tied to raw artifacts.

11. Why is this not pure bare-metal firmware?

- Short answer: ESP-IDF still provides startup, system services, drivers, timers, watchdog APIs, and the FreeRTOS runtime for the RTOS backend.
- Code/files to inspect: `CMakeLists.txt`, `main/app_main.cpp`, `components/platform_esp32s3/`, `docs/bare_metal_porting_notes.md`.
- Failure mode: Calling it pure bare-metal would overstate what the repo proves.
- Better next step: If needed, add a small register-level experiment as a separate bounded artifact.

12. What would a register-level GPIO HAL replace?

- Short answer: It would replace the ESP-IDF GPIO calls in the platform implementation, not the portable app core or execution backend interfaces.
- Code/files to inspect: `components/platform_esp32s3/`, `components/app_core/include/platform_hal.h`, `include/gpio_registers.h`, `src/gpio_registers.cpp`.
- Failure mode: Replacing too much at once could break the HAL boundary and make validation harder.
- Better next step: Implement one narrow GPIO write/read path behind the HAL and compare behavior with tests.

13. What would you do differently if this controlled an actuator instead of a sensor node?

- Short answer: I would add explicit safe states, command validation, timeout-to-disable behavior, stronger fault latching, and more rigorous integration tests around output behavior.
- Code/files to inspect: `src/state_machine.c`, `src/app_state.cpp`, `components/app_core/src/app_core.cpp`.
- Failure mode: Sensor fault reporting is not enough for actuator safety; output control must fail safe.
- Better next step: Prototype an actuator-safe state machine in host-native tests before touching hardware behavior.

14. How would you prove this system remains stable after 24 hours?

- Short answer: Run a bounded long-duration profile that records heap floor, stack high-water marks, queue depths, watchdog resets, sample count, telemetry count, and fault count.
- Code/files to inspect: `docs/runtime_profile.md`, `scripts/analyze_runtime_profile.py`, `src/runtime_health.cpp`.
- Failure mode: Short runs can miss leaks, rare queue pressure, or timing debt.
- Better next step: Add a repeatable 24-hour runtime collection procedure and analysis output.

15. How would you debug a crash that only appears under ISR burst load?

- Short answer: Reproduce with controlled button bursts, inspect overflow flags and queue depth, capture backtraces, and isolate ISR-to-task handoff timing.
- Code/files to inspect: `src/button.cpp`, `components/app_backends/src/app_rtos_backend.cpp`, `docs/debugging_gdb.md`.
- Failure mode: The crash may be hidden by timing sensitivity or by unsafe ISR/task shared state.
- Better next step: Add a burst-load test plan plus trace or debugger evidence when real capture is available.
