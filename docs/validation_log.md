# Validation Log

| Claim | Status | Evidence |
|---|---:|---|
| ESP-IDF RTOS backend builds | Verified locally | `idf.py -B build-rtos-pr3 -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.rtos" set-target esp32s3 build` |
| ESP-IDF cooperative backend builds | Verified locally | `idf.py -B build-cooperative-pr3 -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.ci.cooperative" set-target esp32s3 build` |
| App core excludes runtime/vendor headers | Verified locally | `scripts/check_app_core_includes.sh` |
| Native logic tests pass | Verified locally | `pio test -e native`, 53 test cases across 9 suites; also run by the `native-tests` CI job |
| Legacy PlatformIO XIAO ESP32S3 firmware builds | Verified locally | `pio run -e seeed_xiao_esp32s3` |
| Wokwi simulation configured | Configured | `wokwi.toml`, `diagram.json`, `esp32dev` simulation pin map |
| Physical XIAO ESP32S3 serial bring-up | Captured | `docs/hardware_bringup.md`, `artifacts/hardware/esp32_serial_log.txt` |
| Physical ADC fault-injection behavior | Captured | `docs/hardware_fault_injection.md`, `artifacts/hardware/esp32_fault_injection_log.txt` |
| Oscilloscope GPIO timing trace | Captured | `docs/hardware_oscilloscope_trace.md`, `artifacts/hardware/oscilloscope_trace_midpoint.png` |
| Logic analyzer GPIO trace | Recorded capture in repo; provenance to be confirmed by the author | `docs/logic_analyzer_trace.md`, `artifacts/hardware/logic_analyzer_trace.csv`, `artifacts/hardware/logic_analyzer_trace_summary.json`. Recorded conditions: 1.0 s window, 24 MHz sample rate, Saleae Logic Pro 8, RTOS backend, no fault injected |
| JTAG | Unavailable | No hardware available |
| Physical long-run stability | Deferred | Not part of current evidence set |

Current validation covers buildability, native behavior, HAL boundary enforcement, bounded physical serial evidence, physical ADC fault injection, a selected oscilloscope GPIO trace, and a 1-second recorded logic-analyzer capture whose provenance should be confirmed by the author.

This validation does not prove deterministic hard real-time behavior under all ESP-IDF system conditions, physical ADC accuracy, production readiness, field reliability, JTAG debugging, long-run stability, or timing beyond the 1-second capture window.
