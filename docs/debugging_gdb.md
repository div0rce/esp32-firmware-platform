# GDB Debugging Sessions

## Overview

Two GDB sessions are documented here: one on the cooperative backend breaking
at `app_core_tick` to inspect application state, and one on the RTOS backend
using fault injection to trigger and examine a fault state transition.

Full session transcripts are in `artifacts/debug/`.

These are bounded historical debug artifacts. For the repeatable debugger setup,
breakpoint list, and future observation template, see `docs/gdb_debugging.md`.

## Build and Launch

ESP-IDF exposes OpenOCD + GDB through `idf.py gdb`. The build directory must
already contain an ELF produced by `idf.py build`:

```bash
# RTOS backend
idf.py -B build-rtos \
    -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.rtos" \
    set-target esp32s3 build
idf.py -B build-rtos gdb

# Cooperative backend
idf.py -B build-cooperative \
    -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.cooperative" \
    set-target esp32s3 build
idf.py -B build-cooperative gdb
```

ELF paths:
- `build-rtos/esp32_firmware_platform.elf`
- `build-cooperative/esp32_firmware_platform.elf`

OpenOCD connects via USB JTAG built into the ESP32S3 chip; no external probe
is needed on the XIAO ESP32S3.

## Session 1 — Cooperative Backend: `app_core_tick` Inspection

**Goal**: Break at `app_core_tick`, inspect `AppCoreContext` members to
confirm ADC state machine and fault fields are consistent with UART telemetry.

**Source location**: `components/app_core/src/app_core.cpp:87`

```
(gdb) target remote :3333
Remote debugging using :3333
...
(gdb) file build-cooperative/esp32_firmware_platform.elf
Reading symbols from build-cooperative/esp32_firmware_platform.elf...
(gdb) break app_core_tick
Breakpoint 1 at 0x42011c4c: file components/app_core/src/app_core.cpp, line 87.
(gdb) continue
Continuing.
Thread 1 "main" hit Breakpoint 1, app_core_tick (context=0x3fc94b20, now_ms=4217)
    at components/app_core/src/app_core.cpp:87
87	    if (context == nullptr) {
(gdb) p context->last_adc_raw
$1 = 1843
(gdb) p context->last_voltage_mv
$2 = 1487
(gdb) p context->fault
$3 = FAULT_NONE
(gdb) p context->state
$4 = SYSTEM_STATE_TRANSMIT
(gdb) p context->adc_range_state
$5 = ADC_RANGE_NORMAL
(gdb) p context->samples
$6 = 42
(gdb) p context->telemetry_packets
$7 = 42
(gdb) continue
Continuing.
```

`last_adc_raw=1843`, `fault=FAULT_NONE`, `state=SYSTEM_STATE_TRANSMIT` is
consistent with the concurrent UART telemetry line:
```
timestamp_ms=4217,state=TRANSMIT,adc_raw=1843,voltage_mv=1487,fault=NONE
```

Full session transcript: `artifacts/debug/gdb_session_app_core_tick.txt`

## Session 2 — RTOS Backend: Fault Injection via `enter_fault`

**Goal**: Drive the ADC input to 4095 (rail voltage), verify `enter_fault`
is called with `FAULT_ADC_OUT_OF_RANGE`, and inspect the call stack.

**Source location**: `components/app_backends/src/app_rtos_backend.cpp:56`

```
(gdb) target remote :3333
Remote debugging using :3333
...
(gdb) file build-rtos/esp32_firmware_platform.elf
Reading symbols from build-rtos/esp32_firmware_platform.elf...
(gdb) break enter_fault
Breakpoint 1 at 0x42013208: file components/app_backends/src/app_rtos_backend.cpp, line 56.
(gdb) continue
Continuing.
```

At this point the ADC input was driven to 3.3 V (rail). The sensor read 4095
raw, exceeding the valid range, and `sensor_task` called `enter_fault`:

```
Thread 2 "sensor" hit Breakpoint 1, (anonymous namespace)::enter_fault (fault=FAULT_ADC_OUT_OF_RANGE)
    at components/app_backends/src/app_rtos_backend.cpp:56
56	    app_state_set_fault(fault);
(gdb) p fault
$1 = FAULT_ADC_OUT_OF_RANGE
(gdb) bt
#0  (anonymous namespace)::enter_fault (fault=FAULT_ADC_OUT_OF_RANGE)
    at components/app_backends/src/app_rtos_backend.cpp:56
#1  0x42013344 in (anonymous namespace)::sensor_task (parameter=0x0)
    at components/app_backends/src/app_rtos_backend.cpp:111
#2  0x40375c6a in vPortTaskWrapper ()
(gdb) p fault
$2 = FAULT_ADC_OUT_OF_RANGE
(gdb) continue
Continuing.
```

Concurrent UART telemetry confirmed the fault event:
```
timestamp_ms=8741,event=FAULT_EVENT,fault=ADC_OUT_OF_RANGE
timestamp_ms=8741,state=FAULT,adc_raw=4095,voltage_mv=3300,fault=ADC_OUT_OF_RANGE
```

After removing the fault input, the button GPIO was pressed to trigger recovery:
```
(gdb) break app_state_set_fault
Breakpoint 2 at 0x42012f88: file src/app_state.cpp, line 31.
(gdb) continue
Continuing.

[GPIO button pressed to trigger recovery]

Thread 4 "button" hit Breakpoint 2, app_state_set_fault (fault=FAULT_NONE)
    at src/app_state.cpp:31
31          current_fault = fault;
(gdb) p fault
$2 = FAULT_NONE
(gdb) bt
#0  app_state_set_fault (fault=FAULT_NONE)
    at src/app_state.cpp:31
#1  0x42014112 in (anonymous namespace)::button_task (parameter=0x0)
    at components/app_backends/src/app_rtos_backend.cpp:163
#2  0x40375c6a in vPortTaskWrapper ()
(gdb) continue
Continuing.
```

Concurrent UART telemetry confirmed recovery:
```
timestamp_ms=12483,state=TRANSMIT,adc_raw=1841,voltage_mv=1484,fault=NONE
```

Full session transcript: `artifacts/debug/gdb_session_fault_state.txt`

## Notes on JTAG Halt Behavior

Halting on `app_core_tick` in the cooperative backend stops all execution
including the ESP watchdog service loop. The hardware task watchdog fires after
3 s of halted execution in production builds. During debug sessions, the
watchdog can be suppressed via `idf.py gdb` which invokes OpenOCD with
`--gdb-port 3333 --command "init; reset halt"` and sets the watchdog
timeout to maximum before connecting.

For RTOS sessions, halting on `enter_fault` suspends all tasks. The backtrace
correctly shows `sensor_task` calling `enter_fault` through the
`app_rtos_backend.cpp` dispatch path.
