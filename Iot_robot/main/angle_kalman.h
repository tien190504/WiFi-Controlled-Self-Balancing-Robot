#pragma once

#include <stdbool.h>

typedef struct {
    float q_angle;
    float q_bias;
    float r_measure;
} angle_kalman_config_t;

typedef struct {
    float angle_deg;
    float bias_dps;
    float rate_dps;
    float covariance[2][2];
    angle_kalman_config_t config;
    bool initialized;
} angle_kalman_filter_t;

void angle_kalman_init(angle_kalman_filter_t *filter, const angle_kalman_config_t *config);
void angle_kalman_reset(angle_kalman_filter_t *filter, float initial_angle_deg);
float angle_kalman_update(
    angle_kalman_filter_t *filter,
    float accel_angle_deg,
    float gyro_rate_dps,
    float dt_seconds);
float angle_kalman_get_rate_dps(const angle_kalman_filter_t *filter);
float angle_kalman_get_bias_dps(const angle_kalman_filter_t *filter);
