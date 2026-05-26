#include <unity.h>

#include "fault_classifier.h"

static const fault_classifier_config_t kNominalConfig = {
    .low_threshold_mv = 200U,
    .high_threshold_mv = 3100U,
    .stale_timeout_ms = 1000U,
};

void test_fault_classifier_rejects_null_config() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_INVALID_CONFIG,
        fault_classifier_evaluate(nullptr, 1200U, 0U)
    );
}

void test_fault_classifier_rejects_invalid_threshold_ordering() {
    const fault_classifier_config_t config = {
        .low_threshold_mv = 3100U,
        .high_threshold_mv = 200U,
        .stale_timeout_ms = 1000U,
    };

    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_INVALID_CONFIG,
        fault_classifier_evaluate(&config, 1200U, 0U)
    );
}

void test_fault_classifier_detects_low_adc_fault() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_LOW_ADC,
        fault_classifier_evaluate(&kNominalConfig, 199U, 0U)
    );
}

void test_fault_classifier_detects_high_adc_fault() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_HIGH_ADC,
        fault_classifier_evaluate(&kNominalConfig, 3101U, 0U)
    );
}

void test_fault_classifier_detects_stale_sample() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_STALE_SAMPLE,
        fault_classifier_evaluate(&kNominalConfig, 1200U, 1001U)
    );
}

void test_fault_classifier_accepts_valid_sample() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_OK,
        fault_classifier_evaluate(&kNominalConfig, 1200U, 100U)
    );
}

void test_fault_classifier_low_threshold_boundary_is_ok() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_OK,
        fault_classifier_evaluate(&kNominalConfig, 200U, 0U)
    );
}

void test_fault_classifier_high_threshold_boundary_is_ok() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_OK,
        fault_classifier_evaluate(&kNominalConfig, 3100U, 0U)
    );
}

void test_fault_classifier_stale_timeout_boundary_is_ok() {
    TEST_ASSERT_EQUAL(
        FAULT_CLASSIFIER_OK,
        fault_classifier_evaluate(&kNominalConfig, 1200U, 1000U)
    );
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_fault_classifier_rejects_null_config);
    RUN_TEST(test_fault_classifier_rejects_invalid_threshold_ordering);
    RUN_TEST(test_fault_classifier_detects_low_adc_fault);
    RUN_TEST(test_fault_classifier_detects_high_adc_fault);
    RUN_TEST(test_fault_classifier_detects_stale_sample);
    RUN_TEST(test_fault_classifier_accepts_valid_sample);
    RUN_TEST(test_fault_classifier_low_threshold_boundary_is_ok);
    RUN_TEST(test_fault_classifier_high_threshold_boundary_is_ok);
    RUN_TEST(test_fault_classifier_stale_timeout_boundary_is_ok);
    return UNITY_END();
}
