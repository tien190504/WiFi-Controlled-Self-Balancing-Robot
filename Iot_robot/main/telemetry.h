#pragma once

#include "esp_err.h"
#include "mqtt_client.h"

#include "robot_app.h"

typedef struct {
    float balance_angle_deg;
    float balance_rate_dps;
    float pitch_deg;
    float roll_deg;
    float accel_pitch_deg;
    float accel_roll_deg;
    float pitch_rate_dps;
    float roll_rate_dps;
    float target_angle_deg;
    float balance_trim_deg;
    float left_output;
    float right_output;
    float speed_percent;
    float battery_voltage_v;
    int battery_percent;
    int wifi_rssi;
    bool wifi_connected;
    bool mqtt_connected;
    bool imu_ready;
    bool controller_armed;
    bool fall_detected;
} telemetry_status_t;

esp_err_t telemetry_publish_state_angle(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status);
esp_err_t telemetry_publish_state_sensors(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status);
esp_err_t telemetry_publish_state_speed(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status);
esp_err_t telemetry_publish_state_full(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status);
esp_err_t telemetry_publish_heartbeat(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    int wifi_rssi,
    int battery_percent);
esp_err_t telemetry_publish_event(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const robot_event_message_t *event);
