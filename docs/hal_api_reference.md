# HAL API Reference

> Generated from `hal_schema.yml` v1.0.0

## Enums

### `platform_gpio_id_t`

| Value | Integer |
|-------|---------|
| `PLATFORM_GPIO_STATUS_LED` | 0 |
| `PLATFORM_GPIO_BUTTON` | 1 |

### `platform_trace_id_t`

| Value | Integer |
|-------|---------|
| `PLATFORM_TRACE_SAMPLE` | 0 |
| `PLATFORM_TRACE_TELEMETRY` | 1 |
| `PLATFORM_TRACE_FAULT` | 2 |
| `PLATFORM_TRACE_LOOP` | 3 |

### `platform_reset_reason_t`

| Value | Integer |
|-------|---------|
| `PLATFORM_RESET_REASON_UNKNOWN` | 0 |
| `PLATFORM_RESET_REASON_POWER_ON` | 1 |
| `PLATFORM_RESET_REASON_SOFTWARE` | 2 |
| `PLATFORM_RESET_REASON_WATCHDOG` | 3 |
| `PLATFORM_RESET_REASON_EXTERNAL` | 4 |
| `PLATFORM_RESET_REASON_DEEP_SLEEP` | 5 |

## Functions

### `platform_init`

```c
bool platform_init(void);
```

### `platform_time_now_ms`

```c
uint32_t platform_time_now_ms(void);
```

### `platform_time_sleep_ms`

```c
void platform_time_sleep_ms(uint32_t delay_ms);
```

### `platform_adc_read_raw`

```c
bool platform_adc_read_raw(uint16_t* raw_out);
```

### `platform_uart_write_line`

```c
bool platform_uart_write_line(const char* line);
```

### `platform_gpio_write`

```c
void platform_gpio_write(platform_gpio_id_t pin, bool value);
```

### `platform_gpio_read`

```c
bool platform_gpio_read(platform_gpio_id_t pin);
```

### `platform_button_read`

```c
bool platform_button_read(void);
```

### `platform_trace_set`

```c
void platform_trace_set(platform_trace_id_t trace, bool value);
```

### `platform_watchdog_kick`

```c
void platform_watchdog_kick(void);
```

### `platform_reset_reason_get`

```c
platform_reset_reason_t platform_reset_reason_get(void);
```

