#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "app_config.h"
#include "balance_controller.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_check.h"
#include "esp_err.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_smartconfig.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "imu_mpu6050.h"
#include "motor_driver.h"
#include "nvs_flash.h"
#include "robot_app.h"
#include "robot_mqtt.h"
#include "telemetry.h"

typedef struct {
    bool enabled;
    bool calibrated;
    adc_channel_t channel;
    adc_oneshot_unit_handle_t unit_handle;
    adc_cali_handle_t cali_handle;
} battery_monitor_t;

typedef struct {
    bool smartconfig_running;
    bool has_sta_config;
    uint32_t reconnect_attempts;
    char configured_ssid[33];
} wifi_runtime_state_t;

typedef struct {
    robot_command_t command;
    robot_pid_gains_t angle_pid;
    robot_pid_gains_t speed_pid;
    bool angle_pid_valid;
    bool speed_pid_valid;
} control_updates_snapshot_t;

static const char *TAG = "balance_robot";
static const char *LEGACY_MQTT_TOPIC_PREFIX = "robot";
static const int64_t MQTT_RECONNECT_INTERVAL_US = 5000000LL;
static const uint32_t WIFI_RSSI_REFRESH_MS = 500;
static const int64_t STARTUP_SETTLE_US = 1500000LL;
static const int64_t AUTO_ARM_HOLD_US = 500000LL;

static robot_app_state_t s_app;
static robot_mqtt_client_t s_mqtt;
static balance_controller_t s_controller;
static robot_topics_t s_compat_topics;
static battery_monitor_t s_battery;
static wifi_runtime_state_t s_wifi;
static TaskHandle_t s_balance_task_handle;
static esp_timer_handle_t s_control_timer;
static bool s_has_compat_topics;

static bool balance_only_mode_enabled(void)
{
    return ROBOT_BALANCE_ONLY_MODE;
}

static bool demo_disable_tilt_shutdown(void)
{
    return false;
}

static const char *balance_axis_name(void)
{
    return ROBOT_BALANCE_USE_ROLL ? "roll/Y" : "pitch/X";
}

static bool smartconfig_enabled(void)
{
    return ROBOT_WIFI_ENABLE_SMARTCONFIG;
}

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

static void lock_state(void)
{
    xSemaphoreTake(s_app.lock, portMAX_DELAY);
}

static void unlock_state(void)
{
    xSemaphoreGive(s_app.lock);
}

static void queue_event_locked(const char *event_type, const char *description)
{
    snprintf(s_app.pending_event.event_type, sizeof(s_app.pending_event.event_type), "%s", event_type);
    snprintf(s_app.pending_event.description, sizeof(s_app.pending_event.description), "%s", description);
    s_app.pending_event_valid = true;
}

static void queue_event(const char *event_type, const char *description)
{
    lock_state();
    queue_event_locked(event_type, description);
    unlock_state();
}

static bool wifi_config_has_ssid(const wifi_config_t *wifi_config)
{
    return wifi_config != NULL && wifi_config->sta.ssid[0] != '\0';
}

static void copy_wifi_ssid(char *destination, size_t destination_size, const uint8_t *ssid)
{
    if (destination == NULL || destination_size == 0U) {
        return;
    }

    if (ssid == NULL || ssid[0] == '\0') {
        destination[0] = '\0';
        return;
    }

    snprintf(destination, destination_size, "%s", (const char *)ssid);
}

static void fill_wifi_security_defaults(wifi_config_t *wifi_config)
{
    if (wifi_config == NULL) {
        return;
    }

    wifi_config->sta.threshold.authmode = WIFI_AUTH_OPEN;
    wifi_config->sta.pmf_cfg.capable = true;
    wifi_config->sta.pmf_cfg.required = false;
}

static bool build_compile_time_wifi_config(wifi_config_t *wifi_config)
{
    if (wifi_config == NULL || ROBOT_WIFI_SSID[0] == '\0') {
        return false;
    }

    memset(wifi_config, 0, sizeof(*wifi_config));
    snprintf((char *)wifi_config->sta.ssid, sizeof(wifi_config->sta.ssid), "%s", ROBOT_WIFI_SSID);
    snprintf((char *)wifi_config->sta.password, sizeof(wifi_config->sta.password), "%s", ROBOT_WIFI_PASSWORD);
    fill_wifi_security_defaults(wifi_config);
    return true;
}

static esp_err_t apply_wifi_config(const wifi_config_t *wifi_config, const char *source_label)
{
    if (!wifi_config_has_ssid(wifi_config)) {
        s_wifi.has_sta_config = false;
        s_wifi.configured_ssid[0] = '\0';
        return ESP_ERR_INVALID_ARG;
    }

    ESP_RETURN_ON_ERROR(esp_wifi_set_config(WIFI_IF_STA, wifi_config), TAG, "set config failed");
    s_wifi.has_sta_config = true;
    s_wifi.reconnect_attempts = 0;
    copy_wifi_ssid(s_wifi.configured_ssid, sizeof(s_wifi.configured_ssid), wifi_config->sta.ssid);
    ESP_LOGI(TAG, "Wi-Fi profile ready (%s): SSID=%s", source_label, s_wifi.configured_ssid);
    return ESP_OK;
}

static void stop_smartconfig(void)
{
    if (!s_wifi.smartconfig_running) {
        return;
    }

    if (esp_smartconfig_stop() == ESP_OK) {
        ESP_LOGI(TAG, "SmartConfig stopped");
    }
    s_wifi.smartconfig_running = false;
}

static void start_smartconfig_if_needed(const char *reason)
{
    if (!smartconfig_enabled()) {
        return;
    }

    if (s_wifi.smartconfig_running) {
        return;
    }

    const smartconfig_start_config_t smartconfig = SMARTCONFIG_START_CONFIG_DEFAULT();
    ESP_LOGW(TAG, "Starting SmartConfig (%s)", reason != NULL ? reason : "unspecified");
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_smartconfig_set_type(SC_TYPE_ESPTOUCH));
    const esp_err_t err = esp_smartconfig_start(&smartconfig);
    if (err == ESP_OK || err == ESP_ERR_INVALID_STATE) {
        s_wifi.smartconfig_running = true;
        queue_event("wifi_provisioning", "Waiting for Wi-Fi credentials from phone");
    } else {
        ESP_LOGE(TAG, "Failed to start SmartConfig: %s", esp_err_to_name(err));
    }
}

static void build_topics_with_prefix(robot_topics_t *topics, const char *topic_prefix)
{
    snprintf(topics->control_move, sizeof(topics->control_move), "%s/control/move/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->pid_angle, sizeof(topics->pid_angle), "%s/pid/angle/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->pid_speed, sizeof(topics->pid_speed), "%s/pid/speed/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->state_angle, sizeof(topics->state_angle), "%s/state/angle/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->state_sensors, sizeof(topics->state_sensors), "%s/state/sensors/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->state_speed, sizeof(topics->state_speed), "%s/state/speed/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->state_full, sizeof(topics->state_full), "%s/state/full/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->heartbeat, sizeof(topics->heartbeat), "%s/heartbeat/%s",
             topic_prefix, ROBOT_DEVICE_ID);
    snprintf(topics->event, sizeof(topics->event), "%s/event/%s",
             topic_prefix, ROBOT_DEVICE_ID);
}

static void build_topics(robot_topics_t *topics)
{
    build_topics_with_prefix(topics, ROBOT_MQTT_TOPIC_PREFIX);
}

static esp_err_t init_nvs_flash_storage(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    return err;
}

static bool gpio_to_adc1_channel(int gpio, adc_channel_t *channel)
{
    switch (gpio) {
    case 32:
        *channel = ADC_CHANNEL_4;
        return true;
    case 33:
        *channel = ADC_CHANNEL_5;
        return true;
    case 34:
        *channel = ADC_CHANNEL_6;
        return true;
    case 35:
        *channel = ADC_CHANNEL_7;
        return true;
    case 36:
        *channel = ADC_CHANNEL_0;
        return true;
    case 37:
        *channel = ADC_CHANNEL_1;
        return true;
    case 38:
        *channel = ADC_CHANNEL_2;
        return true;
    case 39:
        *channel = ADC_CHANNEL_3;
        return true;
    default:
        return false;
    }
}

static esp_err_t battery_create_calibration(void)
{
#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
    const adc_cali_curve_fitting_config_t cali_config = {
        .unit_id = ADC_UNIT_1,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    return adc_cali_create_scheme_curve_fitting(&cali_config, &s_battery.cali_handle);
#elif ADC_CALI_SCHEME_LINE_FITTING_SUPPORTED
    const adc_cali_line_fitting_config_t cali_config = {
        .unit_id = ADC_UNIT_1,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    return adc_cali_create_scheme_line_fitting(&cali_config, &s_battery.cali_handle);
#else
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

static esp_err_t battery_monitor_init(void)
{
    memset(&s_battery, 0, sizeof(s_battery));

    if (ROBOT_BATTERY_ADC_PIN < 0) {
        ESP_LOGW(TAG, "Battery monitor disabled: ADC pin < 0");
        return ESP_OK;
    }

    if (!gpio_to_adc1_channel(ROBOT_BATTERY_ADC_PIN, &s_battery.channel)) {
        ESP_LOGW(TAG, "Battery monitor disabled: GPIO %d is not ADC1", ROBOT_BATTERY_ADC_PIN);
        return ESP_OK;
    }

    const adc_oneshot_unit_init_cfg_t unit_config = {
        .unit_id = ADC_UNIT_1,
        .ulp_mode = ADC_ULP_MODE_DISABLE,
    };
    ESP_RETURN_ON_ERROR(adc_oneshot_new_unit(&unit_config, &s_battery.unit_handle), TAG, "adc unit init failed");

    const adc_oneshot_chan_cfg_t channel_config = {
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    ESP_RETURN_ON_ERROR(
        adc_oneshot_config_channel(s_battery.unit_handle, s_battery.channel, &channel_config),
        TAG,
        "adc channel config failed");

    if (battery_create_calibration() == ESP_OK) {
        s_battery.calibrated = true;
    } else {
        ESP_LOGW(TAG, "ADC calibration unavailable, using raw conversion fallback");
    }

    s_battery.enabled = true;
    return ESP_OK;
}

static esp_err_t battery_monitor_read(float *voltage_v, int *percent)
{
    if (!s_battery.enabled) {
        *voltage_v = 0.0f;
        *percent = 0;
        return ESP_OK;
    }

    int raw = 0;
    ESP_RETURN_ON_ERROR(adc_oneshot_read(s_battery.unit_handle, s_battery.channel, &raw), TAG, "adc read failed");

    int adc_mv = 0;
    if (s_battery.calibrated) {
        ESP_RETURN_ON_ERROR(adc_cali_raw_to_voltage(s_battery.cali_handle, raw, &adc_mv), TAG, "adc cali failed");
    } else {
        adc_mv = (raw * 3300) / 4095;
    }

    const float battery_mv = ((float)adc_mv * (float)ROBOT_BATTERY_DIVIDER_X100) / 100.0f;
    *voltage_v = battery_mv / 1000.0f;

    const float normalized =
        (battery_mv - (float)ROBOT_BATTERY_MIN_MV) /
        ((float)ROBOT_BATTERY_MAX_MV - (float)ROBOT_BATTERY_MIN_MV);
    *percent = (int)lroundf(clampf(normalized, 0.0f, 1.0f) * 100.0f);
    return ESP_OK;
}

static float compute_balance_angle_deg(const imu_mpu6050_sample_t *sample)
{
    float angle = ROBOT_BALANCE_USE_ROLL ? sample->roll_deg : sample->pitch_deg;
    if (ROBOT_INVERT_BALANCE_SIGN) {
        angle = -angle;
    }
    return angle;
}

static float compute_balance_rate_dps(const imu_mpu6050_sample_t *sample)
{
    float rate = ROBOT_BALANCE_USE_ROLL ? sample->roll_rate_dps : sample->pitch_rate_dps;
    if (ROBOT_INVERT_BALANCE_SIGN) {
        rate = -rate;
    }
    return rate;
}

static void on_mqtt_command(const robot_command_t *command, void *context)
{
    robot_app_state_t *app = (robot_app_state_t *)context;
    xSemaphoreTake(app->lock, portMAX_DELAY);
    app->command = *command;
    xSemaphoreGive(app->lock);
}

static void on_mqtt_pid(bool angle_pid, const robot_pid_gains_t *pid, void *context)
{
    robot_app_state_t *app = (robot_app_state_t *)context;
    xSemaphoreTake(app->lock, portMAX_DELAY);
    if (angle_pid) {
        app->pending_angle_pid = *pid;
        app->pending_angle_pid_valid = true;
    } else {
        app->pending_speed_pid = *pid;
        app->pending_speed_pid_valid = true;
    }
    xSemaphoreGive(app->lock);
}

static void on_mqtt_connection(bool connected, void *context)
{
    robot_app_state_t *app = (robot_app_state_t *)context;
    xSemaphoreTake(app->lock, portMAX_DELAY);
    app->mqtt_connected = connected;
    xSemaphoreGive(app->lock);
}

static void wifi_event_handler(void *arg, esp_event_base_t event_base, int32_t event_id, void *event_data)
{
    (void)arg;

    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        if (s_wifi.has_sta_config) {
            ESP_LOGI(
                TAG,
                "Wi-Fi start, connecting to %s",
                s_wifi.configured_ssid[0] != '\0' ? s_wifi.configured_ssid : "<saved-profile>");
            ESP_ERROR_CHECK_WITHOUT_ABORT(esp_wifi_connect());
        } else if (smartconfig_enabled()) {
            start_smartconfig_if_needed("no Wi-Fi profile configured");
        } else {
            ESP_LOGW(TAG, "Wi-Fi start skipped: no saved profile and SmartConfig disabled");
        }
        return;
    }

    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        const wifi_event_sta_disconnected_t *event = (const wifi_event_sta_disconnected_t *)event_data;
        lock_state();
        s_app.wifi_connected = false;
        s_app.wifi_rssi = 0;
        unlock_state();
        ESP_LOGW(
            TAG,
            "Wi-Fi disconnected, reason=%d, retry=%lu/%d",
            event != NULL ? event->reason : -1,
            (unsigned long)(s_wifi.reconnect_attempts + 1U),
            ROBOT_WIFI_RETRY_BEFORE_SMARTCONFIG);

        if (s_wifi.smartconfig_running) {
            return;
        }

        if (!s_wifi.has_sta_config) {
            start_smartconfig_if_needed("missing Wi-Fi profile");
            return;
        }

        s_wifi.reconnect_attempts++;
        if (smartconfig_enabled() && s_wifi.reconnect_attempts >= ROBOT_WIFI_RETRY_BEFORE_SMARTCONFIG) {
            start_smartconfig_if_needed("reconnect retries exceeded");
            return;
        }

        ESP_ERROR_CHECK_WITHOUT_ABORT(esp_wifi_connect());
        return;
    }

    if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        const ip_event_got_ip_t *event = (const ip_event_got_ip_t *)event_data;
        lock_state();
        s_app.wifi_connected = true;
        unlock_state();
        s_wifi.reconnect_attempts = 0;
        ESP_LOGI(TAG, "Wi-Fi connected, IP=" IPSTR, IP2STR(&event->ip_info.ip));
        return;
    }

    if (event_base == SC_EVENT && event_id == SC_EVENT_SCAN_DONE) {
        ESP_LOGI(TAG, "SmartConfig scan done");
        return;
    }

    if (event_base == SC_EVENT && event_id == SC_EVENT_FOUND_CHANNEL) {
        ESP_LOGI(TAG, "SmartConfig channel found");
        return;
    }

    if (event_base == SC_EVENT && event_id == SC_EVENT_GOT_SSID_PSWD) {
        const smartconfig_event_got_ssid_pswd_t *event = (const smartconfig_event_got_ssid_pswd_t *)event_data;
        wifi_config_t wifi_config = { 0 };

        if (event == NULL) {
            return;
        }

        memcpy(wifi_config.sta.ssid, event->ssid, sizeof(wifi_config.sta.ssid));
        memcpy(wifi_config.sta.password, event->password, sizeof(wifi_config.sta.password));
        wifi_config.sta.bssid_set = event->bssid_set;
        if (wifi_config.sta.bssid_set) {
            memcpy(wifi_config.sta.bssid, event->bssid, sizeof(wifi_config.sta.bssid));
        }
        fill_wifi_security_defaults(&wifi_config);

        if (apply_wifi_config(&wifi_config, "smartconfig") == ESP_OK) {
            queue_event("wifi_configured", "Received Wi-Fi credentials from phone");
            ESP_ERROR_CHECK_WITHOUT_ABORT(esp_wifi_disconnect());
            ESP_ERROR_CHECK_WITHOUT_ABORT(esp_wifi_connect());
        }
        return;
    }

    if (event_base == SC_EVENT && event_id == SC_EVENT_SEND_ACK_DONE) {
        ESP_LOGI(TAG, "SmartConfig completed");
        stop_smartconfig();
    }
}

static esp_err_t wifi_init_sta(void)
{
    memset(&s_wifi, 0, sizeof(s_wifi));

    esp_err_t err = esp_netif_init();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }

    err = esp_event_loop_create_default();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }

    esp_netif_create_default_wifi_sta();

    const wifi_init_config_t wifi_init_config = WIFI_INIT_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(esp_wifi_init(&wifi_init_config), TAG, "esp_wifi_init failed");
    ESP_RETURN_ON_ERROR(
        esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL),
        TAG,
        "wifi handler register failed");
    ESP_RETURN_ON_ERROR(
        esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL),
        TAG,
        "ip handler register failed");
    ESP_RETURN_ON_ERROR(
        esp_event_handler_register(SC_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL),
        TAG,
        "smartconfig handler register failed");

    ESP_RETURN_ON_ERROR(esp_wifi_set_storage(WIFI_STORAGE_FLASH), TAG, "set storage failed");
    ESP_RETURN_ON_ERROR(esp_wifi_set_mode(WIFI_MODE_STA), TAG, "set mode failed");
    ESP_RETURN_ON_ERROR(esp_wifi_set_ps(WIFI_PS_NONE), TAG, "set power save failed");

    wifi_config_t saved_wifi_config = { 0 };
    if (esp_wifi_get_config(WIFI_IF_STA, &saved_wifi_config) == ESP_OK &&
        wifi_config_has_ssid(&saved_wifi_config)) {
        ESP_RETURN_ON_ERROR(apply_wifi_config(&saved_wifi_config, "flash"), TAG, "apply saved Wi-Fi failed");
    } else {
        wifi_config_t compile_time_wifi_config = { 0 };
        if (build_compile_time_wifi_config(&compile_time_wifi_config)) {
            ESP_RETURN_ON_ERROR(
                apply_wifi_config(&compile_time_wifi_config, "menuconfig"),
                TAG,
                "apply compile-time Wi-Fi failed");
        } else {
            ESP_LOGW(TAG, "No saved Wi-Fi profile found; waiting for SmartConfig from phone");
        }
    }

    ESP_RETURN_ON_ERROR(esp_wifi_start(), TAG, "wifi start failed");
    return ESP_OK;
}

static void refresh_wifi_rssi(void)
{
    bool wifi_connected = false;

    lock_state();
    wifi_connected = s_app.wifi_connected;
    unlock_state();

    if (!wifi_connected) {
        lock_state();
        s_app.wifi_rssi = 0;
        unlock_state();
        return;
    }

    wifi_ap_record_t ap_info;
    if (esp_wifi_sta_get_ap_info(&ap_info) == ESP_OK) {
        lock_state();
        s_app.wifi_rssi = ap_info.rssi;
        unlock_state();
    }
}

static telemetry_status_t snapshot_status(void)
{
    telemetry_status_t status = { 0 };

    lock_state();
    status.balance_angle_deg = s_app.balance_angle_deg;
    status.balance_rate_dps = s_app.balance_rate_dps;
    status.pitch_deg = s_app.imu.pitch_deg;
    status.roll_deg = s_app.imu.roll_deg;
    status.accel_pitch_deg = s_app.imu.accel_pitch_deg;
    status.accel_roll_deg = s_app.imu.accel_roll_deg;
    status.pitch_rate_dps = s_app.imu.pitch_rate_dps;
    status.roll_rate_dps = s_app.imu.roll_rate_dps;
    status.target_angle_deg = s_app.target_angle_deg;
    status.balance_trim_deg = s_app.balance_trim_deg;
    status.left_output = s_app.left_output;
    status.right_output = s_app.right_output;
    status.speed_percent = s_app.speed_percent;
    status.battery_voltage_v = s_app.battery_voltage_v;
    status.battery_percent = s_app.battery_percent;
    status.wifi_rssi = s_app.wifi_rssi;
    status.wifi_connected = s_app.wifi_connected;
    status.mqtt_connected = s_app.mqtt_connected;
    status.imu_ready = s_app.imu_ready;
    status.controller_armed = s_app.controller_armed;
    status.fall_detected = s_app.fall_detected;
    unlock_state();

    return status;
}

static bool take_pending_event(robot_event_message_t *event)
{
    bool has_event = false;

    lock_state();
    if (s_app.pending_event_valid) {
        *event = s_app.pending_event;
        s_app.pending_event_valid = false;
        has_event = true;
    }
    unlock_state();

    return has_event;
}

static void take_control_updates(control_updates_snapshot_t *snapshot)
{
    memset(snapshot, 0, sizeof(*snapshot));

    lock_state();
    snapshot->command = s_app.command;
    snapshot->angle_pid_valid = s_app.pending_angle_pid_valid;
    snapshot->speed_pid_valid = s_app.pending_speed_pid_valid;
    snapshot->angle_pid = s_app.pending_angle_pid;
    snapshot->speed_pid = s_app.pending_speed_pid;
    s_app.pending_angle_pid_valid = false;
    s_app.pending_speed_pid_valid = false;
    s_app.command.has_balance_trim = false;
    s_app.command.has_balance_trim_delta = false;
    s_app.command.capture_balance_trim = false;
    s_app.command.arm_request_pending = false;
    unlock_state();
}

static void update_control_state(
    const imu_mpu6050_sample_t *sample,
    float balance_angle_deg,
    float balance_rate_dps,
    const robot_motor_output_t *output,
    bool imu_ready)
{
    lock_state();
    s_app.imu.pitch_deg = sample->pitch_deg;
    s_app.imu.roll_deg = sample->roll_deg;
    s_app.imu.accel_pitch_deg = sample->accel_pitch_deg;
    s_app.imu.accel_roll_deg = sample->accel_roll_deg;
    s_app.imu.pitch_rate_dps = sample->pitch_rate_dps;
    s_app.imu.roll_rate_dps = sample->roll_rate_dps;
    s_app.imu.accel_x_g = sample->accel_x_g;
    s_app.imu.accel_y_g = sample->accel_y_g;
    s_app.imu.accel_z_g = sample->accel_z_g;
    s_app.imu.gyro_x_dps = sample->gyro_x_dps;
    s_app.imu.gyro_y_dps = sample->gyro_y_dps;
    s_app.imu.gyro_z_dps = sample->gyro_z_dps;
    s_app.balance_angle_deg = balance_angle_deg;
    s_app.balance_rate_dps = balance_rate_dps;
    s_app.target_angle_deg = output->target_angle_deg;
    s_app.balance_trim_deg = balance_controller_get_balance_trim(&s_controller);
    s_app.speed_percent = output->speed_percent;
    s_app.left_output = output->left_norm;
    s_app.right_output = output->right_norm;
    s_app.imu_ready = imu_ready;
    s_app.controller_armed = output->armed;
    s_app.fall_detected = output->fall_detected;

    if (output->fall_detected_now) {
        queue_event_locked("fall_detected", "Tilt exceeded safety threshold, motors stopped");
    }
    if (output->rearmed_now) {
        queue_event_locked("rearmed", "Robot returned within safe tilt and rearmed");
    }
    unlock_state();
}

static void update_battery_state(void)
{
    float voltage_v = 0.0f;
    int percent = 0;
    if (battery_monitor_read(&voltage_v, &percent) != ESP_OK) {
        return;
    }

    lock_state();
    s_app.battery_voltage_v = voltage_v;
    s_app.battery_percent = percent;
    unlock_state();
}

static void apply_balance_trim_command(const robot_command_t *command, float balance_angle_deg)
{
    if (command == NULL) {
        return;
    }

    bool trim_changed = false;
    const char *event_type = "trim_updated";
    const char *event_label = "set";

    if (command->has_balance_trim) {
        balance_controller_set_balance_trim(&s_controller, command->balance_trim_deg);
        trim_changed = true;
        event_type = "trim_set";
        event_label = "set";
    }

    if (command->has_balance_trim_delta) {
        balance_controller_adjust_balance_trim(&s_controller, command->balance_trim_delta_deg);
        trim_changed = true;
        event_type = "trim_adjusted";
        event_label = "adjusted";
    }

    if (command->capture_balance_trim) {
        balance_controller_set_balance_trim(&s_controller, balance_angle_deg);
        trim_changed = true;
        event_type = "trim_captured";
        event_label = "captured";
    }

    if (!trim_changed) {
        return;
    }

    const float trim_deg = balance_controller_get_balance_trim(&s_controller);
    lock_state();
    s_app.balance_trim_deg = trim_deg;
    unlock_state();

    char description[128];
    snprintf(
        description,
        sizeof(description),
        "Balance trim %s to %.2f deg",
        event_label,
        (double)trim_deg);
    queue_event(event_type, description);
}

static void publish_event_to_topics(
    esp_mqtt_client_handle_t mqtt_handle,
    const robot_topics_t *topics,
    const robot_event_message_t *event_message)
{
    if (topics == NULL || event_message == NULL) {
        return;
    }

    telemetry_publish_event(mqtt_handle, topics->event, ROBOT_DEVICE_ID, event_message);
}

static void publish_state_to_topics(
    esp_mqtt_client_handle_t mqtt_handle,
    const robot_topics_t *topics,
    const telemetry_status_t *status)
{
    if (topics == NULL || status == NULL) {
        return;
    }

    telemetry_publish_state_angle(mqtt_handle, topics->state_angle, ROBOT_DEVICE_ID, status);
    telemetry_publish_state_sensors(mqtt_handle, topics->state_sensors, ROBOT_DEVICE_ID, status);
    telemetry_publish_state_speed(mqtt_handle, topics->state_speed, ROBOT_DEVICE_ID, status);
    telemetry_publish_state_full(mqtt_handle, topics->state_full, ROBOT_DEVICE_ID, status);
}

static void publish_heartbeat_to_topics(
    esp_mqtt_client_handle_t mqtt_handle,
    const robot_topics_t *topics,
    const telemetry_status_t *status)
{
    if (topics == NULL || status == NULL) {
        return;
    }

    telemetry_publish_heartbeat(
        mqtt_handle,
        topics->heartbeat,
        ROBOT_DEVICE_ID,
        status->wifi_rssi,
        status->battery_percent);
}

static void control_timer_callback(void *arg)
{
    (void)arg;
    if (s_balance_task_handle != NULL) {
        xTaskNotifyGive(s_balance_task_handle);
    }
}

static void balance_task(void *arg)
{
    (void)arg;

    ESP_LOGI(TAG, "Balance task running on core %d", xPortGetCoreID());

    int64_t last_tick_us = esp_timer_get_time();
    int64_t last_diag_us = 0;
    int64_t startup_quiet_until_us = last_tick_us + STARTUP_SETTLE_US;
    int64_t auto_arm_started_us = 0;
    while (true) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);

        const int64_t now_us = esp_timer_get_time();
        float dt_s = (float)(now_us - last_tick_us) / 1000000.0f;
        if (dt_s <= 0.0f) {
            dt_s = (float)ROBOT_CONTROL_INTERVAL_US / 1000000.0f;
        }
        last_tick_us = now_us;

        control_updates_snapshot_t updates;
        take_control_updates(&updates);

        if (updates.angle_pid_valid) {
            balance_controller_set_angle_pid(&s_controller, &updates.angle_pid);
            lock_state();
            s_app.angle_pid = updates.angle_pid;
            unlock_state();
        }
        if (updates.speed_pid_valid) {
            balance_controller_set_speed_pid(&s_controller, &updates.speed_pid);
            lock_state();
            s_app.speed_pid = updates.speed_pid;
            unlock_state();
        }
        if (updates.command.arm_request_pending) {
            balance_controller_set_armed(&s_controller, updates.command.arm_requested);
        }

        imu_mpu6050_sample_t sample = { 0 };
        const esp_err_t imu_err = imu_mpu6050_update(dt_s, &sample);
        if (imu_err != ESP_OK) {
            ESP_LOGE(TAG, "IMU read failed: %s", esp_err_to_name(imu_err));
            motor_driver_stop();
            queue_event("imu_error", "Failed to read MPU6050");
            continue;
        }

        const float balance_angle_deg = compute_balance_angle_deg(&sample);
        const float balance_rate_dps = compute_balance_rate_dps(&sample);
        apply_balance_trim_command(&updates.command, balance_angle_deg);

        if (!balance_controller_is_armed(&s_controller)) {
            s_controller.last_balance_angle_deg = balance_angle_deg;

            if (now_us >= startup_quiet_until_us) {
                if (fabsf(balance_angle_deg) <= ROBOT_REARM_TILT_DEG) {
                    if (auto_arm_started_us == 0) {
                        auto_arm_started_us = now_us;
                    } else if ((now_us - auto_arm_started_us) >= AUTO_ARM_HOLD_US) {
                        balance_controller_set_armed(&s_controller, true);
                    }
                } else {
                    auto_arm_started_us = 0;
                }
            } else {
                auto_arm_started_us = 0;
            }

            if (!balance_controller_is_armed(&s_controller)) {
                balance_controller_reset(&s_controller);
                motor_driver_stop();

                robot_motor_output_t waiting_output = { 0 };
                update_control_state(&sample, balance_angle_deg, balance_rate_dps, &waiting_output, true);

                if ((now_us - last_diag_us) >= 200000LL) {
                    printf(
                        "accX: %.2f accY: %.2f accZ: %.2f\n",
                        (double)sample.accel_x_g,
                        (double)sample.accel_y_g,
                        (double)sample.accel_z_g);
                    ESP_LOGI(
                        TAG,
                        "WAIT axis=%s pitch=%.2f roll=%.2f accelPitch=%.2f accelRoll=%.2f angle=%.2f rate=%.2f trim=%.2f ready_in_ms=%ld arm_hold_ms=%ld",
                        balance_axis_name(),
                        (double)sample.pitch_deg,
                        (double)sample.roll_deg,
                        (double)sample.accel_pitch_deg,
                        (double)sample.accel_roll_deg,
                        (double)balance_angle_deg,
                        (double)balance_rate_dps,
                        (double)balance_controller_get_balance_trim(&s_controller),
                        (long)((startup_quiet_until_us > now_us) ? ((startup_quiet_until_us - now_us) / 1000LL) : 0L),
                        (long)((auto_arm_started_us > 0) ? ((now_us - auto_arm_started_us) / 1000LL) : 0L));
                    last_diag_us = now_us;
                }
                continue;
            }
        }

        const bool command_fresh =
            (now_us - updates.command.updated_at_us) <= ((int64_t)ROBOT_COMMAND_TIMEOUT_MS * 1000LL);

        const balance_controller_input_t input = {
            .balance_angle_deg = balance_angle_deg,
            .balance_rate_dps = balance_rate_dps,
            .drive_command = updates.command.speed,
            .turn_command = updates.command.turn,
            .command_fresh = command_fresh,
            .has_target_angle_override = updates.command.has_target_angle,
            .target_angle_override_deg = updates.command.target_angle_deg,
            .dt_s = dt_s,
            .now_us = now_us,
        };
        robot_motor_output_t output = { 0 };
        balance_controller_update(&s_controller, &input, &output);

        if (output.armed) {
            motor_driver_set_output(output.left_norm, output.right_norm);
        } else {
            motor_driver_stop();
        }

        update_control_state(&sample, balance_angle_deg, balance_rate_dps, &output, true);

        if ((now_us - last_diag_us) >= 200000LL) {
            printf(
                "accX: %.2f accY: %.2f accZ: %.2f\n",
                (double)sample.accel_x_g,
                (double)sample.accel_y_g,
                (double)sample.accel_z_g);
            ESP_LOGI(
                TAG,
                "BAL axis=%s pitch=%.2f roll=%.2f accelPitch=%.2f accelRoll=%.2f angle=%.2f rate=%.2f trim=%.2f target=%.2f left=%.2f right=%.2f armed=%d fall=%d",
                balance_axis_name(),
                (double)sample.pitch_deg,
                (double)sample.roll_deg,
                (double)sample.accel_pitch_deg,
                (double)sample.accel_roll_deg,
                (double)balance_angle_deg,
                (double)balance_rate_dps,
                (double)balance_controller_get_balance_trim(&s_controller),
                (double)output.target_angle_deg,
                (double)output.left_norm,
                (double)output.right_norm,
                output.armed,
                output.fall_detected);
            last_diag_us = now_us;
        }
    }
}

static void mqtt_task(void *arg)
{
    (void)arg;

    ESP_LOGI(TAG, "MQTT task running on core %d", xPortGetCoreID());

    int64_t last_telemetry_us = 0;
    int64_t last_heartbeat_us = 0;
    int64_t last_rssi_us = 0;
    int64_t last_reconnect_us = 0;

    while (true) {
        const int64_t now_us = esp_timer_get_time();

        if ((now_us - last_rssi_us) >= ((int64_t)WIFI_RSSI_REFRESH_MS * 1000LL)) {
            refresh_wifi_rssi();
            update_battery_state();
            last_rssi_us = now_us;
        }

        const bool mqtt_connected = robot_mqtt_is_connected(&s_mqtt);
        const esp_mqtt_client_handle_t mqtt_handle = robot_mqtt_handle(&s_mqtt);
        if (!mqtt_connected && mqtt_handle != NULL &&
            (now_us - last_reconnect_us) >= MQTT_RECONNECT_INTERVAL_US) {
            const esp_err_t reconnect_err = esp_mqtt_client_reconnect(mqtt_handle);
            if (reconnect_err == ESP_OK) {
                last_reconnect_us = now_us;
            }
        }

        if (mqtt_connected && mqtt_handle != NULL) {
            robot_event_message_t event_message = { 0 };
            if (take_pending_event(&event_message)) {
                publish_event_to_topics(mqtt_handle, &s_app.topics, &event_message);
                if (s_has_compat_topics) {
                    publish_event_to_topics(mqtt_handle, &s_compat_topics, &event_message);
                }
            }

            if ((now_us - last_telemetry_us) >= ((int64_t)ROBOT_TELEMETRY_INTERVAL_MS * 1000LL)) {
                const telemetry_status_t status = snapshot_status();
                publish_state_to_topics(mqtt_handle, &s_app.topics, &status);
                if (s_has_compat_topics) {
                    publish_state_to_topics(mqtt_handle, &s_compat_topics, &status);
                }
                last_telemetry_us = now_us;
            }

            if ((now_us - last_heartbeat_us) >= ((int64_t)ROBOT_HEARTBEAT_INTERVAL_MS * 1000LL)) {
                const telemetry_status_t status = snapshot_status();
                publish_heartbeat_to_topics(mqtt_handle, &s_app.topics, &status);
                if (s_has_compat_topics) {
                    publish_heartbeat_to_topics(mqtt_handle, &s_compat_topics, &status);
                }
                last_heartbeat_us = now_us;
            }
        }

        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

static void setup_application_state(void)
{
    memset(&s_app, 0, sizeof(s_app));
    s_app.lock = xSemaphoreCreateMutex();
    s_app.angle_pid.p = ROBOT_DEFAULT_ANGLE_P;
    s_app.angle_pid.i = ROBOT_DEFAULT_ANGLE_I;
    s_app.angle_pid.d = ROBOT_DEFAULT_ANGLE_D;
    s_app.speed_pid.p = ROBOT_DEFAULT_SPEED_P;
    s_app.speed_pid.i = ROBOT_DEFAULT_SPEED_I;
    s_app.speed_pid.d = ROBOT_DEFAULT_SPEED_D;
    s_app.balance_trim_deg = ROBOT_BALANCE_TRIM_DEG;
    build_topics(&s_app.topics);
    s_has_compat_topics = strcmp(ROBOT_MQTT_TOPIC_PREFIX, LEGACY_MQTT_TOPIC_PREFIX) != 0;
    if (s_has_compat_topics) {
        build_topics_with_prefix(&s_compat_topics, LEGACY_MQTT_TOPIC_PREFIX);
    } else {
        memset(&s_compat_topics, 0, sizeof(s_compat_topics));
    }
}

static void setup_modules(void)
{
    const imu_mpu6050_config_t imu_config = {
        .port = I2C_NUM_0,
        .sda_pin = (gpio_num_t)ROBOT_SDA_PIN,
        .scl_pin = (gpio_num_t)ROBOT_SCL_PIN,
        .clock_speed_hz = 400000,
        .complementary_alpha = ROBOT_IMU_ALPHA,
        .kalman_q_angle = ROBOT_KALMAN_Q_ANGLE,
        .kalman_q_bias = ROBOT_KALMAN_Q_BIAS,
        .kalman_r_measure = ROBOT_KALMAN_R_MEASURE,
    };
    ESP_ERROR_CHECK(imu_mpu6050_init(&imu_config));
    const uint32_t calibration_samples = ROBOT_STARTUP_ZERO_CALIBRATION ? ROBOT_STARTUP_ZERO_SAMPLES : 50U;
    ESP_ERROR_CHECK(imu_mpu6050_calibrate(calibration_samples, 5));

    const motor_driver_config_t motor_config = {
        .left_step_pin = (gpio_num_t)ROBOT_LEFT_STEP_PIN,
        .left_dir_pin = (gpio_num_t)ROBOT_LEFT_DIR_PIN,
        .right_step_pin = (gpio_num_t)ROBOT_RIGHT_STEP_PIN,
        .right_dir_pin = (gpio_num_t)ROBOT_RIGHT_DIR_PIN,
        .enable_pin = (gpio_num_t)ROBOT_ENABLE_PIN,
        .min_frequency_hz = ROBOT_MOTOR_MIN_FREQ_HZ,
        .max_frequency_hz = ROBOT_MOTOR_MAX_FREQ_HZ,
        .stop_deadband = ROBOT_MOTOR_STOP_DEADBAND,
        .invert_left_direction = ROBOT_INVERT_LEFT_MOTOR,
        .invert_right_direction = ROBOT_INVERT_RIGHT_MOTOR,
    };
    ESP_ERROR_CHECK(motor_driver_init(&motor_config));

    const balance_controller_config_t controller_config = {
        .max_tilt_deg = demo_disable_tilt_shutdown() ? 1000.0f : ROBOT_MAX_TILT_DEG,
        .rearm_tilt_deg = demo_disable_tilt_shutdown() ? 1000.0f : ROBOT_REARM_TILT_DEG,
        .rearm_hold_ms = demo_disable_tilt_shutdown() ? 0U : ROBOT_REARM_HOLD_MS,
        .max_target_angle_deg = ROBOT_TARGET_ANGLE_LIMIT_DEG,
        .max_drive_target_angle_deg = ROBOT_DRIVE_TARGET_ANGLE_LIMIT_DEG,
        .target_angle_slew_rate_dps = ROBOT_TARGET_SLEW_RATE_DPS,
        .balance_trim_deg = ROBOT_BALANCE_TRIM_DEG,
        .max_turn_bias = ROBOT_TURN_BIAS_LIMIT,
        .output_limit = ROBOT_PID_OUTPUT_LIMIT,
        .armed_on_boot = ROBOT_AUTO_ARM_ON_BOOT,
    };
    balance_controller_init(&s_controller, &controller_config, &s_app.angle_pid, &s_app.speed_pid);

    ESP_LOGI(
        TAG,
        "IMU estimator=Kalman Q_angle=%.5f Q_bias=%.5f R_measure=%.3f",
        (double)ROBOT_KALMAN_Q_ANGLE,
        (double)ROBOT_KALMAN_Q_BIAS,
        (double)ROBOT_KALMAN_R_MEASURE);

    if (!balance_only_mode_enabled()) {
        ESP_ERROR_CHECK(battery_monitor_init());
        update_battery_state();
    }
}

static void setup_network(void)
{
    ESP_ERROR_CHECK(init_nvs_flash_storage());
    ESP_ERROR_CHECK(wifi_init_sta());

    const robot_mqtt_config_t mqtt_config = {
        .host = ROBOT_MQTT_HOST,
        .port = ROBOT_MQTT_PORT,
        .username = ROBOT_MQTT_USERNAME,
        .password = ROBOT_MQTT_PASSWORD,
        .topics = &s_app.topics,
        .compat_topics = s_has_compat_topics ? &s_compat_topics : NULL,
        .command_callback = on_mqtt_command,
        .pid_callback = on_mqtt_pid,
        .connection_callback = on_mqtt_connection,
        .context = &s_app,
    };
    ESP_ERROR_CHECK(robot_mqtt_init(&s_mqtt, &mqtt_config));
    ESP_ERROR_CHECK(robot_mqtt_start(&s_mqtt));
    s_app.mqtt_client = robot_mqtt_handle(&s_mqtt);
}

void app_main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);

    setup_application_state();
    setup_modules();
    if (!balance_only_mode_enabled()) {
        setup_network();

        ESP_LOGI(TAG, "Topics:");
        ESP_LOGI(TAG, "  CMD  %s", s_app.topics.control_move);
        ESP_LOGI(TAG, "  PIDA %s", s_app.topics.pid_angle);
        ESP_LOGI(TAG, "  PIDS %s", s_app.topics.pid_speed);
        ESP_LOGI(TAG, "  ANGL %s", s_app.topics.state_angle);
        ESP_LOGI(TAG, "  SNSR %s", s_app.topics.state_sensors);
        ESP_LOGI(TAG, "  SPED %s", s_app.topics.state_speed);
        ESP_LOGI(TAG, "  FULL %s", s_app.topics.state_full);
        ESP_LOGI(TAG, "  HRTB %s", s_app.topics.heartbeat);
        ESP_LOGI(TAG, "  EVNT %s", s_app.topics.event);
        if (s_has_compat_topics) {
            ESP_LOGI(TAG, "Legacy topic compatibility enabled:");
            ESP_LOGI(TAG, "  CMD  %s", s_compat_topics.control_move);
            ESP_LOGI(TAG, "  PIDA %s", s_compat_topics.pid_angle);
            ESP_LOGI(TAG, "  PIDS %s", s_compat_topics.pid_speed);
            ESP_LOGI(TAG, "  ANGL %s", s_compat_topics.state_angle);
            ESP_LOGI(TAG, "  SNSR %s", s_compat_topics.state_sensors);
            ESP_LOGI(TAG, "  SPED %s", s_compat_topics.state_speed);
            ESP_LOGI(TAG, "  FULL %s", s_compat_topics.state_full);
            ESP_LOGI(TAG, "  HRTB %s", s_compat_topics.heartbeat);
            ESP_LOGI(TAG, "  EVNT %s", s_compat_topics.event);
        }
    } else {
        ESP_LOGW(TAG, "Balance-only mode enabled");
        ESP_LOGW(TAG, "Wi-Fi, MQTT, telemetry, and battery monitor are disabled");
        if (demo_disable_tilt_shutdown()) {
            ESP_LOGW(TAG, "Demo mode: tilt shutdown is disabled");
        }
        ESP_LOGI(
            TAG,
            "Angle PID mode=%s P=%.2f I=%.2f D=%.2f output_limit=%.2f axis=%s drive_limit=%.2f slew=%.1fdeg/s invertBal=%d invertL=%d invertR=%d",
            ROBOT_ANGLE_PID_MODE_NAME,
            (double)s_app.angle_pid.p,
            (double)s_app.angle_pid.i,
            (double)s_app.angle_pid.d,
            (double)ROBOT_PID_OUTPUT_LIMIT,
            balance_axis_name(),
            (double)ROBOT_DRIVE_TARGET_ANGLE_LIMIT_DEG,
            (double)ROBOT_TARGET_SLEW_RATE_DPS,
            ROBOT_INVERT_BALANCE_SIGN,
            ROBOT_INVERT_LEFT_MOTOR,
            ROBOT_INVERT_RIGHT_MOTOR);
        if (ROBOT_ANGLE_PID_USES_ZN) {
            ESP_LOGI(
                TAG,
                "ZN inputs Ku=%.2f Tu=%.3fs",
                (double)ROBOT_ZN_KU,
                (double)ROBOT_ZN_TU_S);
        }
    }

    if (xTaskCreatePinnedToCore(balance_task, "balance_task", 6144, NULL, 10, &s_balance_task_handle, 1) != pdPASS) {
        ESP_LOGE(TAG, "Failed to create balance task");
        ESP_ERROR_CHECK(ESP_FAIL);
    }
    if (!balance_only_mode_enabled() &&
        xTaskCreatePinnedToCore(mqtt_task, "mqtt_task", 6144, NULL, 5, NULL, 0) != pdPASS) {
        ESP_LOGE(TAG, "Failed to create MQTT task");
        ESP_ERROR_CHECK(ESP_FAIL);
    }

    const esp_timer_create_args_t timer_args = {
        .callback = control_timer_callback,
        .arg = NULL,
        .dispatch_method = ESP_TIMER_TASK,
        .name = "balance_loop",
        .skip_unhandled_events = true,
    };
    ESP_ERROR_CHECK(esp_timer_create(&timer_args, &s_control_timer));
    ESP_ERROR_CHECK(esp_timer_start_periodic(s_control_timer, ROBOT_CONTROL_INTERVAL_US));

    ESP_LOGI(TAG, "Balance robot setup complete. Control period=%dus", ROBOT_CONTROL_INTERVAL_US);
}
