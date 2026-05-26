#ifndef FAULT_CLASSIFIER_H
#define FAULT_CLASSIFIER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    FAULT_CLASSIFIER_OK = 0,
    FAULT_CLASSIFIER_LOW_ADC,
    FAULT_CLASSIFIER_HIGH_ADC,
    FAULT_CLASSIFIER_STALE_SAMPLE,
    FAULT_CLASSIFIER_INVALID_CONFIG
} fault_classifier_result_t;

typedef struct {
    uint16_t low_threshold_mv;
    uint16_t high_threshold_mv;
    uint32_t stale_timeout_ms;
} fault_classifier_config_t;

fault_classifier_result_t fault_classifier_evaluate(
    const fault_classifier_config_t *config,
    uint16_t sample_mv,
    uint32_t sample_age_ms
);

#ifdef __cplusplus
}
#endif

#endif
