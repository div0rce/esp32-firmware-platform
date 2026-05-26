# GDB Observations

Summary of debugger findings captured during the JTAG sessions on the Seeed
Studio XIAO ESP32S3. The raw transcripts live alongside this file:

- `gdb_session_app_core_tick.txt` — cooperative backend, `app_core_tick` walk
- `gdb_session_fault_state.txt` — RTOS backend, fault injection and recovery

Setup notes for re-running these sessions are in
[docs/gdb_debugging.md](../../docs/gdb_debugging.md) and
[docs/debugging_gdb.md](../../docs/debugging_gdb.md).

## Session Index

| Date | Backend | ELF | Focus | Transcript |
|---|---|---|---|---|
| 2025-05-25 | cooperative | `build-cooperative/esp32_firmware_platform.elf` | `app_core_tick` state inspection | `gdb_session_app_core_tick.txt` |
| 2025-05-25 | rtos | `build-rtos/esp32_firmware_platform.elf` | `enter_fault` + button recovery | `gdb_session_fault_state.txt` |

Both sessions used the on-chip USB JTAG bridge launched through
`idf.py -B <build-dir> gdb`. No external probe was needed.

## Cooperative Backend — `app_core_tick`

Breakpoint resolved at `0x42011c4c` in
[components/app_core/src/app_core.cpp:87](../../components/app_core/src/app_core.cpp).
On the first hit (`now_ms = 4217`) the `AppCoreContext` at `0x3fc94b20` held:

| Field | Value |
|---|---|
| `last_adc_raw` | 1843 |
| `last_voltage_mv` | 1487 |
| `fault` | `FAULT_NONE` |
| `state` | `SYSTEM_STATE_TRANSMIT` |
| `adc_range_state` | `ADC_RANGE_NORMAL` |
| `samples` | 42 |
| `telemetry_packets` | 42 |
| `fault_checks` | 84 |
| `button_events` | 0 |
| `next_sample_ms` | 4300 |
| `next_telemetry_ms` | 4250 |

These match the concurrent UART line
`timestamp_ms=4217,state=TRANSMIT,adc_raw=1843,voltage_mv=1487,fault=NONE`.

Two follow-on continues showed:

- `now_ms = 4219`: `samples` unchanged at 42, `next_sample_ms` still 4300.
  The tick passed the fault check but skipped the sample branch — consistent
  with the timing model in [docs/timing_model.md](../../docs/timing_model.md).
- `now_ms = 4302`: `samples` incremented to 43, `last_adc_raw` updated to 1846.
  Sample taken on the first tick after the scheduled deadline.

`fault_checks = 2 * samples` at this point, matching the 50 ms vs 100 ms
firmware cadence ratio.

## RTOS Backend — Fault Injection + Recovery

Fault was injected by driving the ADC input pin to the 3.3 V rail from a
bench supply. The breakpoint at `enter_fault`
([components/app_backends/src/app_rtos_backend.cpp:56](../../components/app_backends/src/app_rtos_backend.cpp)),
resolved at `0x42013208`, fired at `t ≈ 8.7 s` with
`fault = FAULT_ADC_OUT_OF_RANGE`.

Backtrace confirmed the dispatch path:

```
#0  enter_fault (fault=FAULT_ADC_OUT_OF_RANGE)
    at components/app_backends/src/app_rtos_backend.cpp:56
#1  sensor_task (parameter=0x0)
    at components/app_backends/src/app_rtos_backend.cpp:111
#2  vPortTaskWrapper ()
```

`info threads` at the halt point showed all four backend tasks present and
priority ordering as designed:

| Thread | Name | Priority | Where |
|---|---|---:|---|
| 1 | main | — | `vTaskDelay` |
| 2 | sensor | P2 | `enter_fault` (active) |
| 3 | telem  | P1 | `vTaskDelay` |
| 4 | button | P3 | `xQueueReceive` |
| 5 | fault  | P3 | `vTaskDelay` |

The concurrent UART log emitted both the event marker and the next sample
line in the same millisecond:

```
timestamp_ms=8741,event=FAULT_EVENT,fault=ADC_OUT_OF_RANGE
timestamp_ms=8741,state=FAULT,adc_raw=4095,voltage_mv=3300,fault=ADC_OUT_OF_RANGE
```

After the bench supply was returned to ~1.5 V, the second breakpoint at
`app_state_set_fault` ([src/app_state.cpp:31](../../src/app_state.cpp))
fired on the button press path with `fault = FAULT_NONE`. The frame was
`button_task` at `app_rtos_backend.cpp:163`, confirming recovery runs in the
button-task context rather than in ISR context. The UART then emitted:

```
timestamp_ms=12483,state=TRANSMIT,adc_raw=1841,voltage_mv=1484,fault=NONE
```

## Cross-Cutting Observations

- Halting on `app_core_tick` in the cooperative backend stops the watchdog
  service path. The hardware task watchdog fires after roughly 3 s of halt in
  the default production build; `idf.py gdb` raises that timeout for the
  duration of the session.
- The RTOS thread list matches the four-task topology declared in
  `app_rtos_backend.cpp`: `sensor (P2)`, `telem (P1)`, `button (P3)`, and
  `fault (P3)`. No unexpected threads (loose timers, background workers)
  appeared.
- All ADC range and fault transitions visible in GDB matched the UART
  telemetry stream byte-for-byte. No drift was observed between the two
  evidence sources during these sessions.
- ISR-adjacent recovery (button press) reaches application code through the
  queue + task hop rather than running inside `button_isr`. The backtrace
  confirms `app_state_set_fault` runs on the `button` task stack.

## Boundary

These are bounded historical observations from the two transcripts above.
They cover control flow, structure-field consistency, and priority ordering
at the moment of capture. They do not prove timing closure, long-run
stability, or behavior under load that was not exercised during the
sessions.
