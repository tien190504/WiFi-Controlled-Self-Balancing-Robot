#include "angle_kalman.h"

#include <string.h>

void angle_kalman_init(angle_kalman_filter_t *filter, const angle_kalman_config_t *config)
{
    if (filter == NULL || config == NULL) {
        return;
    }

    memset(filter, 0, sizeof(*filter));
    filter->config = *config;
}

void angle_kalman_reset(angle_kalman_filter_t *filter, float initial_angle_deg)
{
    if (filter == NULL) {
        return;
    }

    filter->angle_deg = initial_angle_deg;
    filter->bias_dps = 0.0f;
    filter->rate_dps = 0.0f;
    memset(filter->covariance, 0, sizeof(filter->covariance));
    filter->initialized = true;
}

float angle_kalman_update(
    angle_kalman_filter_t *filter,
    float accel_angle_deg,
    float gyro_rate_dps,
    float dt_seconds)
{
    if (filter == NULL || dt_seconds <= 0.0f) {
        return accel_angle_deg;
    }

    if (!filter->initialized) {
        angle_kalman_reset(filter, accel_angle_deg);
    }

    filter->rate_dps = gyro_rate_dps - filter->bias_dps;
    filter->angle_deg += dt_seconds * filter->rate_dps;

    filter->covariance[0][0] += dt_seconds *
        ((dt_seconds * filter->covariance[1][1]) - filter->covariance[0][1] -
         filter->covariance[1][0] + filter->config.q_angle);
    filter->covariance[0][1] -= dt_seconds * filter->covariance[1][1];
    filter->covariance[1][0] -= dt_seconds * filter->covariance[1][1];
    filter->covariance[1][1] += filter->config.q_bias * dt_seconds;

    const float innovation = accel_angle_deg - filter->angle_deg;
    const float innovation_covariance = filter->covariance[0][0] + filter->config.r_measure;
    const float kalman_gain_angle = filter->covariance[0][0] / innovation_covariance;
    const float kalman_gain_bias = filter->covariance[1][0] / innovation_covariance;

    filter->angle_deg += kalman_gain_angle * innovation;
    filter->bias_dps += kalman_gain_bias * innovation;

    const float p00 = filter->covariance[0][0];
    const float p01 = filter->covariance[0][1];

    filter->covariance[0][0] -= kalman_gain_angle * p00;
    filter->covariance[0][1] -= kalman_gain_angle * p01;
    filter->covariance[1][0] -= kalman_gain_bias * p00;
    filter->covariance[1][1] -= kalman_gain_bias * p01;

    return filter->angle_deg;
}

float angle_kalman_get_rate_dps(const angle_kalman_filter_t *filter)
{
    return filter != NULL ? filter->rate_dps : 0.0f;
}

float angle_kalman_get_bias_dps(const angle_kalman_filter_t *filter)
{
    return filter != NULL ? filter->bias_dps : 0.0f;
}
