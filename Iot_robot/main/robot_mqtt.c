#include "robot_mqtt.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_event.h"
#include "esp_idf_version.h"
#include "esp_log.h"
#include "esp_timer.h"

static const char *TAG = "robot_mqtt";

static float clampf(float value, float min_value, float max_value)
{
    if (value < min_value) {
        return min_value;
    }
    if (value > max_value) {
        return max_value;
    }
    return value;
}

static bool topic_matches(const char *incoming_topic, const char *expected_topic)
{
    return incoming_topic != NULL && expected_topic != NULL && strcmp(incoming_topic, expected_topic) == 0;
}

static void apply_symbolic_command(robot_command_t *command, const char *value)
{
    if (strcmp(value, "forward") == 0) {
        command->speed = 1.0f;
        command->turn = 0.0f;
    } else if (strcmp(value, "backward") == 0) {
        command->speed = -1.0f;
        command->turn = 0.0f;
    } else if (strcmp(value, "left") == 0) {
        command->speed = 0.0f;
        command->turn = -1.0f;
    } else if (strcmp(value, "right") == 0) {
        command->speed = 0.0f;
        command->turn = 1.0f;
    } else if (strcmp(value, "stop") == 0) {
        command->speed = 0.0f;
        command->turn = 0.0f;
    }
}

static void handle_control_message(robot_mqtt_client_t *client, cJSON *json)
{
    if (client->config.command_callback == NULL) {
        return;
    }

    robot_command_t command = { 0 };
    command.updated_at_us = esp_timer_get_time();

    const cJSON *speed = cJSON_GetObjectItemCaseSensitive(json, "speed");
    const cJSON *turn = cJSON_GetObjectItemCaseSensitive(json, "turn");
    const cJSON *target_angle = cJSON_GetObjectItemCaseSensitive(json, "targetAngle");
    const cJSON *balance_trim = cJSON_GetObjectItemCaseSensitive(json, "balanceTrim");
    const cJSON *balance_trim_delta = cJSON_GetObjectItemCaseSensitive(json, "balanceTrimDelta");
    const cJSON *capture_balance_trim = cJSON_GetObjectItemCaseSensitive(json, "captureBalanceTrim");
    const cJSON *zero_trim = cJSON_GetObjectItemCaseSensitive(json, "zeroTrim");
    const cJSON *armed = cJSON_GetObjectItemCaseSensitive(json, "armed");
    const cJSON *symbolic = cJSON_GetObjectItemCaseSensitive(json, "command");

    if (cJSON_IsNumber(speed)) {
        command.speed = clampf((float)speed->valuedouble, -1.0f, 1.0f);
    }
    if (cJSON_IsNumber(turn)) {
        command.turn = clampf((float)turn->valuedouble, -1.0f, 1.0f);
    }
    if (cJSON_IsNumber(target_angle)) {
        command.target_angle_deg = (float)target_angle->valuedouble;
        command.has_target_angle = true;
    }
    if (cJSON_IsNumber(balance_trim)) {
        command.balance_trim_deg = (float)balance_trim->valuedouble;
        command.has_balance_trim = true;
    }
    if (cJSON_IsNumber(balance_trim_delta)) {
        command.balance_trim_delta_deg = (float)balance_trim_delta->valuedouble;
        command.has_balance_trim_delta = true;
    }
    if ((cJSON_IsBool(capture_balance_trim) && cJSON_IsTrue(capture_balance_trim)) ||
        (cJSON_IsBool(zero_trim) && cJSON_IsTrue(zero_trim))) {
        command.capture_balance_trim = true;
    }
    if (cJSON_IsBool(armed)) {
        command.arm_requested = cJSON_IsTrue(armed);
        command.arm_request_pending = true;
    }
    if (cJSON_IsString(symbolic) && symbolic->valuestring != NULL) {
        apply_symbolic_command(&command, symbolic->valuestring);
    }

    client->config.command_callback(&command, client->config.context);
}

static void handle_pid_message(robot_mqtt_client_t *client, cJSON *json, bool angle_pid)
{
    if (client->config.pid_callback == NULL) {
        return;
    }

    const cJSON *p = cJSON_GetObjectItemCaseSensitive(json, "P");
    const cJSON *i = cJSON_GetObjectItemCaseSensitive(json, "I");
    const cJSON *d = cJSON_GetObjectItemCaseSensitive(json, "D");
    if (!cJSON_IsNumber(p) || !cJSON_IsNumber(i) || !cJSON_IsNumber(d)) {
        return;
    }

    const robot_pid_gains_t gains = {
        .p = (float)p->valuedouble,
        .i = (float)i->valuedouble,
        .d = (float)d->valuedouble,
    };
    client->config.pid_callback(angle_pid, &gains, client->config.context);
}

static void mqtt_event_handler(void *handler_args, esp_event_base_t base, int32_t event_id, void *event_data)
{
    (void)base;
    robot_mqtt_client_t *client = (robot_mqtt_client_t *)handler_args;
    esp_mqtt_event_handle_t event = event_data;

    switch ((esp_mqtt_event_id_t)event_id) {
    case MQTT_EVENT_CONNECTED:
        client->connected = true;
        esp_mqtt_client_subscribe(client->client, client->config.topics->control_move, 0);
        esp_mqtt_client_subscribe(client->client, client->config.topics->pid_angle, 0);
        esp_mqtt_client_subscribe(client->client, client->config.topics->pid_speed, 0);
        if (client->config.compat_topics != NULL) {
            if (!topic_matches(client->config.compat_topics->control_move, client->config.topics->control_move)) {
                esp_mqtt_client_subscribe(client->client, client->config.compat_topics->control_move, 0);
            }
            if (!topic_matches(client->config.compat_topics->pid_angle, client->config.topics->pid_angle)) {
                esp_mqtt_client_subscribe(client->client, client->config.compat_topics->pid_angle, 0);
            }
            if (!topic_matches(client->config.compat_topics->pid_speed, client->config.topics->pid_speed)) {
                esp_mqtt_client_subscribe(client->client, client->config.compat_topics->pid_speed, 0);
            }
        }
        if (client->config.connection_callback != NULL) {
            client->config.connection_callback(true, client->config.context);
        }
        ESP_LOGI(TAG, "MQTT connected");
        break;

    case MQTT_EVENT_DISCONNECTED:
        client->connected = false;
        if (client->config.connection_callback != NULL) {
            client->config.connection_callback(false, client->config.context);
        }
        ESP_LOGW(TAG, "MQTT disconnected");
        break;

    case MQTT_EVENT_DATA: {
        char *topic = calloc((size_t)event->topic_len + 1U, sizeof(char));
        char *payload = calloc((size_t)event->data_len + 1U, sizeof(char));
        if (topic == NULL || payload == NULL) {
            free(topic);
            free(payload);
            return;
        }

        memcpy(topic, event->topic, (size_t)event->topic_len);
        memcpy(payload, event->data, (size_t)event->data_len);

        cJSON *json = cJSON_Parse(payload);
        if (json != NULL) {
            if (topic_matches(topic, client->config.topics->control_move) ||
                (client->config.compat_topics != NULL &&
                 topic_matches(topic, client->config.compat_topics->control_move))) {
                handle_control_message(client, json);
            } else if (topic_matches(topic, client->config.topics->pid_angle) ||
                       (client->config.compat_topics != NULL &&
                        topic_matches(topic, client->config.compat_topics->pid_angle))) {
                handle_pid_message(client, json, true);
            } else if (topic_matches(topic, client->config.topics->pid_speed) ||
                       (client->config.compat_topics != NULL &&
                        topic_matches(topic, client->config.compat_topics->pid_speed))) {
                handle_pid_message(client, json, false);
            }
            cJSON_Delete(json);
        }

        free(topic);
        free(payload);
        break;
    }

    case MQTT_EVENT_ERROR:
        ESP_LOGW(TAG, "MQTT error event received");
        break;

    default:
        break;
    }
}

esp_err_t robot_mqtt_init(robot_mqtt_client_t *client, const robot_mqtt_config_t *config)
{
    if (client == NULL || config == NULL || config->host == NULL || config->topics == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    memset(client, 0, sizeof(*client));
    client->config = *config;
    snprintf(client->broker_uri, sizeof(client->broker_uri), "mqtt://%s:%u", config->host, config->port);
    return ESP_OK;
}

esp_err_t robot_mqtt_start(robot_mqtt_client_t *client)
{
    if (client == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    if (client->client != NULL) {
        return ESP_OK;
    }

    esp_mqtt_client_config_t mqtt_config = { 0 };
#if ESP_IDF_VERSION_MAJOR >= 5
    mqtt_config.broker.address.uri = client->broker_uri;
    mqtt_config.credentials.username = client->config.username;
    mqtt_config.credentials.authentication.password = client->config.password;
    mqtt_config.session.keepalive = 30;
    mqtt_config.network.reconnect_timeout_ms = 5000;
#else
    mqtt_config.uri = client->broker_uri;
    mqtt_config.username = client->config.username;
    mqtt_config.password = client->config.password;
    mqtt_config.keepalive = 30;
#endif

    client->client = esp_mqtt_client_init(&mqtt_config);
    if (client->client == NULL) {
        return ESP_ERR_NO_MEM;
    }

    ESP_ERROR_CHECK(esp_mqtt_client_register_event(
        client->client,
        ESP_EVENT_ANY_ID,
        mqtt_event_handler,
        client));

    return esp_mqtt_client_start(client->client);
}

void robot_mqtt_stop(robot_mqtt_client_t *client)
{
    if (client == NULL || client->client == NULL) {
        return;
    }

    esp_mqtt_client_stop(client->client);
    esp_mqtt_client_destroy(client->client);
    client->client = NULL;
    client->connected = false;
}

bool robot_mqtt_is_connected(const robot_mqtt_client_t *client)
{
    return client != NULL && client->connected;
}

esp_mqtt_client_handle_t robot_mqtt_handle(const robot_mqtt_client_t *client)
{
    return client != NULL ? client->client : NULL;
}
