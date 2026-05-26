# RTOS Task Design

## Task Priority Assignment

| Task | Priority | Rationale |
|---|---|---|
| `fault_task` | 3 (highest app) | Must respond to watchdog timeouts and queue-overflow conditions within the 50 ms fault-check cadence, unblocked by any application task |
| `button_task` | 3 | Recovery from fault state must be equally responsive; co-equal with `fault_task` so neither starves the other |
| `sensor_task` | 2 | ADC acquisition must not be starved by telemetry output; placed above `telemetry_task` so the sensor pipeline always runs ahead of reporting |
| `telemetry_task` | 1 (lowest app) | UART output has the largest latency budget; deprioritized so it never blocks acquisition or fault monitoring |

All application tasks run below ESP-IDF system tasks (idle, timer service, and WiFi stack).

## ISR Design: Button Interrupt

`button_isr()` in `src/button.cpp` is registered on the falling edge of `BUTTON_PIN`
via `gpio_attach_falling_interrupt`. Each decision below is load-bearing:

| Decision | Reason |
|---|---|
| `IRAM_ATTR` on ISR and helper | ESP32 instruction cache may service a flash read when the interrupt fires. An ISR in flash stalls until the cache is free, causing unbounded latency or a cache-access fault. Placing ISR code in IRAM eliminates this hazard. |
| `xQueueSendFromISR` with timeout 0 | Blocking inside an ISR is forbidden; a zero-timeout non-blocking send is the correct FreeRTOS pattern. Queue-full is handled by the overflow flag, not by blocking. |
| `portYIELD_FROM_ISR(higher_priority_task_woken)` | If `button_task` was blocked on `xQueueReceive` and was made ready by this send, the ISR requests an immediate context switch at ISR exit rather than waiting for the next scheduler tick. This minimizes the latency between button press and task response. |
| `xTaskGetTickCountFromISR()` | Tick-count read that does not re-enter the scheduler; safe to call from ISR context on ESP32. |
| `portENTER_CRITICAL_ISR` / `portEXIT_CRITICAL_ISR` for overflow flag | ISR-context critical section that masks interrupts on the current core without calling `vTaskSuspendAll` (which is illegal from ISR context on multi-core ESP32-S3). |

## Critical Section Policy

Two types of critical sections are used based on whether the protected code is
called from ISR context:

| Context | Primitive | Sites |
|---|---|---|
| Task-to-task | `portMUX_TYPE` + `portENTER_CRITICAL` / `portEXIT_CRITICAL` | `runtime_health.cpp` counters, `app_rtos_backend.cpp` sample timestamp, overflow-flag read paths in `sampling_timer.cpp` and `button.cpp` |
| ISR-to-task | `portMUX_TYPE` + `portENTER_CRITICAL_ISR` / `portEXIT_CRITICAL_ISR` | `button.cpp` overflow-flag write path from `button_isr` |

The overflow flag in `button.cpp` is written from ISR context
(`button_set_overflow_from_isr`) and read from task context
(`button_consume_overflow`). Both paths lock the same `portMUX_TYPE`; the ISR
writer uses `portENTER_CRITICAL_ISR` while the task reader uses
`portENTER_CRITICAL`. This forms a correct mutual exclusion pair across the
ISR/task boundary on both single-core and multi-core ESP32 targets.

## Stack Sizing and Watermark Monitoring

Stack sizes are compile-time constants in `include/app_config.h`.

| Task | Stack (words) | Rationale |
|---|---|---|
| `sensor_task` | 4096 | Sensor math, ADC call chain, queue sends, optional stress-mode path |
| `telemetry_task` | 4096 | UART string formatting, `RuntimeHealthFields` capture including stack-watermark reads |
| `button_task` | 2048 | Minimal: queue receive, debounce arithmetic, state transition |
| `fault_task` | 2048 | Periodic flag checks and timestamp comparisons only; no formatting or large local buffers |

`runtime_health_capture()` reads `uxTaskGetStackHighWaterMark()` for all four tasks
on every `RUNTIME_HEALTH_PERIOD_MS` interval and emits the results as `stack_sensor`,
`stack_telemetry`, `stack_button`, and `stack_fault` in the `RUNTIME_HEALTH`
telemetry line. Heap free and minimum-free-since-boot are captured via
`esp_get_free_heap_size()` and `esp_get_minimum_free_heap_size()`.

## Queue Design and Overflow Handling

| Queue | Capacity | Producer | Consumer | Overflow action |
|---|---|---|---|---|
| `sample_request_queue` | 16 | `sampling_timer_callback` (timer task context) | `sensor_task` | Sets `sample_request_overflow` flag; `fault_task` detects and enters `FAULT_SAMPLE_TIMER_FAILED` |
| `sensor_sample_queue` | 16 | `sensor_task` | `telemetry_task` | `sensor_task` calls `enter_fault(FAULT_SENSOR_QUEUE_SEND_FAILED)` directly |
| `button_event_queue` | 8 | `button_isr` (ISR context) | `button_task` | Sets `button_queue_overflow` flag via ISR-safe critical section; `fault_task` detects and enters `FAULT_BUTTON_QUEUE_SEND_FAILED` |

Queue depth at time of capture is included in every `RUNTIME_HEALTH` event
(`queue_sample_req`, `queue_sensor`, `queue_button`).

## Watchdog Integration

All four application tasks register with the ESP task watchdog
(`watchdog_register_current_task`) at startup. Each task's main loop ends with
`watchdog_reset_current_task`. The `TASK_WATCHDOG_TIMEOUT_SECONDS` bound (3 s)
ensures any task that hard-blocks triggers an ESP system-level reset.

An application-level watchdog runs inside `fault_task`: if `sensor_task` has not
updated `last_sample_timestamp_ms` within `APP_WATCHDOG_TIMEOUT_MS` (1000 ms),
`fault_task` enters `FAULT_WATCHDOG_TIMEOUT`. This catches ADC or queue stalls
that the 3-second hardware watchdog would not detect within its window.

The two-watchdog design (hardware ESP task watchdog + application-level sampling
watchdog) provides a layered safety net: the hardware watchdog guards against
task hangs and the application watchdog guards against silent sampling failures.
