#include "telemetry.h"

#include <stdbool.h>

#include "cJSON.h"

static esp_err_t publish_json(esp_mqtt_client_handle_t client, const char *topic, cJSON *json)
{
    if (client == NULL || topic == NULL || json == NULL) {
        cJSON_Delete(json);
        return ESP_ERR_INVALID_ARG;
    }

    char *payload = cJSON_PrintUnformatted(json);
    cJSON_Delete(json);
    if (payload == NULL) {
        return ESP_ERR_NO_MEM;
    }

    const int msg_id = esp_mqtt_client_publish(client, topic, payload, 0, 0, false);
    cJSON_free(payload);
    return (msg_id >= 0) ? ESP_OK : ESP_FAIL;
}

static cJSON *create_base_payload(const char *device_id)
{
    cJSON *json = cJSON_CreateObject();
    if (json == NULL) {
        return NULL;
    }

    if (!cJSON_AddStringToObject(json, "deviceId", device_id)) {
        cJSON_Delete(json);
        return NULL;
    }

    return json;
}

esp_err_t telemetry_publish_state_angle(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status)
{
    if (status == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddNumberToObject(json, "angle", status->balance_angle_deg);
    cJSON_AddNumberToObject(json, "balanceRate", status->balance_rate_dps);
    cJSON_AddNumberToObject(json, "pitch", status->pitch_deg);
    cJSON_AddNumberToObject(json, "roll", status->roll_deg);
    cJSON_AddNumberToObject(json, "targetAngle", status->target_angle_deg);
    cJSON_AddNumberToObject(json, "balanceTrim", status->balance_trim_deg);
    cJSON_AddBoolToObject(json, "armed", status->controller_armed);
    cJSON_AddBoolToObject(json, "fallDetected", status->fall_detected);

    return publish_json(client, topic, json);
}

esp_err_t telemetry_publish_state_sensors(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status)
{
    if (status == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddNumberToObject(json, "x", status->pitch_deg);
    cJSON_AddNumberToObject(json, "y", status->roll_deg);
    cJSON_AddNumberToObject(json, "z", status->balance_angle_deg);
    cJSON_AddNumberToObject(json, "accelPitch", status->accel_pitch_deg);
    cJSON_AddNumberToObject(json, "accelRoll", status->accel_roll_deg);
    cJSON_AddNumberToObject(json, "pitchRate", status->pitch_rate_dps);
    cJSON_AddNumberToObject(json, "rollRate", status->roll_rate_dps);
    cJSON_AddNumberToObject(json, "balanceRate", status->balance_rate_dps);
    cJSON_AddNumberToObject(json, "pitch", status->pitch_deg);
    cJSON_AddNumberToObject(json, "roll", status->roll_deg);
    cJSON_AddNumberToObject(json, "targetAngle", status->target_angle_deg);

    return publish_json(client, topic, json);
}

esp_err_t telemetry_publish_state_speed(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status)
{
    if (status == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddNumberToObject(json, "speed", status->speed_percent);
    cJSON_AddNumberToObject(json, "speedPercent", status->speed_percent);
    cJSON_AddNumberToObject(json, "leftOutput", status->left_output);
    cJSON_AddNumberToObject(json, "rightOutput", status->right_output);

    return publish_json(client, topic, json);
}

esp_err_t telemetry_publish_state_full(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const telemetry_status_t *status)
{
    if (status == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddNumberToObject(json, "angle", status->balance_angle_deg);
    cJSON_AddNumberToObject(json, "balanceRate", status->balance_rate_dps);
    cJSON_AddNumberToObject(json, "pitch", status->pitch_deg);
    cJSON_AddNumberToObject(json, "roll", status->roll_deg);
    cJSON_AddNumberToObject(json, "accelPitch", status->accel_pitch_deg);
    cJSON_AddNumberToObject(json, "accelRoll", status->accel_roll_deg);
    cJSON_AddNumberToObject(json, "pitchRate", status->pitch_rate_dps);
    cJSON_AddNumberToObject(json, "rollRate", status->roll_rate_dps);
    cJSON_AddNumberToObject(json, "targetAngle", status->target_angle_deg);
    cJSON_AddNumberToObject(json, "balanceTrim", status->balance_trim_deg);
    cJSON_AddNumberToObject(json, "leftOutput", status->left_output);
    cJSON_AddNumberToObject(json, "rightOutput", status->right_output);
    cJSON_AddNumberToObject(json, "speed", status->speed_percent);
    cJSON_AddNumberToObject(json, "speedPercent", status->speed_percent);
    cJSON_AddNumberToObject(json, "x", status->pitch_deg);
    cJSON_AddNumberToObject(json, "y", status->roll_deg);
    cJSON_AddNumberToObject(json, "z", status->balance_angle_deg);
    cJSON_AddNumberToObject(json, "batteryVoltage", status->battery_voltage_v);
    cJSON_AddNumberToObject(json, "batteryPercent", status->battery_percent);
    cJSON_AddNumberToObject(json, "wifiRssi", status->wifi_rssi);
    cJSON_AddBoolToObject(json, "wifiConnected", status->wifi_connected);
    cJSON_AddBoolToObject(json, "mqttConnected", status->mqtt_connected);
    cJSON_AddBoolToObject(json, "imuReady", status->imu_ready);
    cJSON_AddBoolToObject(json, "armed", status->controller_armed);
    cJSON_AddBoolToObject(json, "fallDetected", status->fall_detected);

    return publish_json(client, topic, json);
}

esp_err_t telemetry_publish_heartbeat(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    int wifi_rssi,
    int battery_percent)
{
    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddStringToObject(json, "status", "ONLINE");
    cJSON_AddNumberToObject(json, "wifiRssi", wifi_rssi);
    cJSON_AddNumberToObject(json, "batteryPercent", battery_percent);
    return publish_json(client, topic, json);
}

esp_err_t telemetry_publish_event(
    esp_mqtt_client_handle_t client,
    const char *topic,
    const char *device_id,
    const robot_event_message_t *event)
{
    if (event == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    cJSON *json = create_base_payload(device_id);
    if (json == NULL) {
        return ESP_ERR_NO_MEM;
    }

    cJSON_AddStringToObject(json, "eventType", event->event_type);
    cJSON_AddStringToObject(json, "description", event->description);
    return publish_json(client, topic, json);
}
