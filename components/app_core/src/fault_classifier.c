#include "fault_classifier.h"

fault_classifier_result_t fault_classifier_evaluate(
    const fault_classifier_config_t *config,
    uint16_t sample_mv,
    uint32_t sample_age_ms
) {
    if (config == NULL) {
        return FAULT_CLASSIFIER_INVALID_CONFIG;
    }

    if (config->low_threshold_mv > config->high_threshold_mv) {
        return FAULT_CLASSIFIER_INVALID_CONFIG;
    }

    if (sample_age_ms > config->stale_timeout_ms) {
        return FAULT_CLASSIFIER_STALE_SAMPLE;
    }

    if (sample_mv < config->low_threshold_mv) {
        return FAULT_CLASSIFIER_LOW_ADC;
    }

    if (sample_mv > config->high_threshold_mv) {
        return FAULT_CLASSIFIER_HIGH_ADC;
    }

    return FAULT_CLASSIFIER_OK;
}
