#include "balance_controller.h"

#include <math.h>
#include <string.h>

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

static void clear_pid_state(balance_controller_t *controller)
{
    controller->integral = 0.0f;
    controller->speed_integral = 0.0f;
    controller->current_target_angle_deg = controller->config.balance_trim_deg;
    controller->estimated_speed_norm = 0.0f;
    controller->previous_estimated_speed_norm = 0.0f;
    controller->rearm_started_us = 0;
}

static float slew_towards(float current, float target, float max_step)
{
    const float delta = target - current;
    if (delta > max_step) {
        return current + max_step;
    }
    if (delta < -max_step) {
        return current - max_step;
    }
    return target;
}

static float speed_estimate_alpha(float dt_s)
{
    return clampf(dt_s * 8.0f, 0.0f, 1.0f);
}

static bool drive_command_active(float drive_command)
{
    return fabsf(drive_command) >= 0.05f;
}

static float speed_feedback_limit_deg(const balance_controller_t *controller)
{
    return controller->config.max_drive_target_angle_deg * 0.35f;
}

void balance_controller_init(
    balance_controller_t *controller,
    const balance_controller_config_t *config,
    const robot_pid_gains_t *initial_angle_pid,
    const robot_pid_gains_t *initial_speed_pid)
{
    memset(controller, 0, sizeof(*controller));
    controller->config = *config;
    controller->angle_pid = *initial_angle_pid;
    controller->speed_pid_reserved = *initial_speed_pid;
    controller->current_target_angle_deg = config->balance_trim_deg;
    controller->armed = config->armed_on_boot;
}

void balance_controller_set_angle_pid(balance_controller_t *controller, const robot_pid_gains_t *pid)
{
    controller->angle_pid = *pid;
    clear_pid_state(controller);
}

void balance_controller_set_speed_pid(balance_controller_t *controller, const robot_pid_gains_t *pid)
{
    controller->speed_pid_reserved = *pid;
    controller->speed_integral = 0.0f;
}

void balance_controller_set_balance_trim(balance_controller_t *controller, float trim_deg)
{
    if (controller == NULL) {
        return;
    }

    controller->config.balance_trim_deg = clampf(
        trim_deg,
        -controller->config.max_target_angle_deg,
        controller->config.max_target_angle_deg);
    if (!controller->armed || controller->fall_latched) {
        controller->current_target_angle_deg = controller->config.balance_trim_deg;
    }
}

void balance_controller_adjust_balance_trim(balance_controller_t *controller, float delta_deg)
{
    if (controller == NULL) {
        return;
    }

    balance_controller_set_balance_trim(controller, controller->config.balance_trim_deg + delta_deg);
}

float balance_controller_get_balance_trim(const balance_controller_t *controller)
{
    return controller != NULL ? controller->config.balance_trim_deg : 0.0f;
}

void balance_controller_set_armed(balance_controller_t *controller, bool armed)
{
    if (!armed) {
        controller->armed = false;
        clear_pid_state(controller);
        return;
    }

    if (fabsf(controller->last_balance_angle_deg) <= controller->config.rearm_tilt_deg) {
        controller->fall_latched = false;
        controller->armed = true;
        clear_pid_state(controller);
    }
}

void balance_controller_reset(balance_controller_t *controller)
{
    clear_pid_state(controller);
}

bool balance_controller_is_armed(const balance_controller_t *controller)
{
    return controller->armed && !controller->fall_latched;
}

void balance_controller_update(
    balance_controller_t *controller,
    const balance_controller_input_t *input,
    robot_motor_output_t *output)
{
    memset(output, 0, sizeof(*output));

    controller->last_balance_angle_deg = input->balance_angle_deg;

    const float drive_command = input->command_fresh ? clampf(input->drive_command, -1.0f, 1.0f) : 0.0f;
    const float turn_command = input->command_fresh ? clampf(input->turn_command, -1.0f, 1.0f) : 0.0f;
    const float dt_s = input->dt_s > 0.0f ? input->dt_s : 0.005f;
    const float balance_angle_deg = input->balance_angle_deg;
    const float balance_rate_dps = input->balance_rate_dps;

    if (fabsf(balance_angle_deg) >= controller->config.max_tilt_deg) {
        if (!controller->fall_latched) {
            controller->fall_latched = true;
            controller->armed = false;
            clear_pid_state(controller);
            output->fall_detected_now = true;
        }
    }

    if (controller->fall_latched) {
        if (fabsf(balance_angle_deg) <= controller->config.rearm_tilt_deg) {
            if (controller->rearm_started_us == 0) {
                controller->rearm_started_us = input->now_us;
            } else if ((input->now_us - controller->rearm_started_us) >=
                       ((int64_t)controller->config.rearm_hold_ms * 1000LL)) {
                controller->fall_latched = false;
                controller->armed = true;
                clear_pid_state(controller);
                output->rearmed_now = true;
            }
        } else {
            controller->rearm_started_us = 0;
        }
    }

    if (!controller->armed || controller->fall_latched) {
        output->armed = false;
        output->fall_detected = controller->fall_latched;
        return;
    }

    float desired_target_angle_deg = 0.0f;
    if (input->has_target_angle_override) {
        desired_target_angle_deg = clampf(
            input->target_angle_override_deg,
            -controller->config.max_target_angle_deg,
            controller->config.max_target_angle_deg);
        controller->speed_integral = 0.0f;
    } else if (drive_command_active(drive_command)) {
        const float drive_feedforward_deg =
            drive_command * controller->config.max_drive_target_angle_deg;
        const float feedback_limit_deg = speed_feedback_limit_deg(controller);
        const float speed_error = drive_command - controller->estimated_speed_norm;
        const float speed_integral_limit = controller->speed_pid_reserved.i > 0.0001f
            ? feedback_limit_deg / controller->speed_pid_reserved.i
            : feedback_limit_deg;
        controller->speed_integral = clampf(
            controller->speed_integral + (speed_error * dt_s),
            -speed_integral_limit,
            speed_integral_limit);

        const float speed_rate =
            (controller->estimated_speed_norm - controller->previous_estimated_speed_norm) / dt_s;
        const float speed_output =
            (controller->speed_pid_reserved.p * speed_error) +
            (controller->speed_pid_reserved.i * controller->speed_integral) +
            (controller->speed_pid_reserved.d * (-speed_rate));
        const float speed_feedback_deg = clampf(
            speed_output * (controller->config.max_drive_target_angle_deg / controller->config.output_limit),
            -feedback_limit_deg,
            feedback_limit_deg);
        desired_target_angle_deg = clampf(
            drive_feedforward_deg + speed_feedback_deg,
            -controller->config.max_drive_target_angle_deg,
            controller->config.max_drive_target_angle_deg);
    } else {
        controller->speed_integral = 0.0f;
        controller->estimated_speed_norm = 0.0f;
        controller->previous_estimated_speed_norm = 0.0f;
    }
    desired_target_angle_deg += controller->config.balance_trim_deg;
    desired_target_angle_deg = clampf(
        desired_target_angle_deg,
        -controller->config.max_target_angle_deg,
        controller->config.max_target_angle_deg);

    const float slew_step =
        fmaxf(controller->config.target_angle_slew_rate_dps * dt_s, 0.01f);
    controller->current_target_angle_deg = slew_towards(
        controller->current_target_angle_deg,
        desired_target_angle_deg,
        slew_step);

    const float error = controller->current_target_angle_deg - balance_angle_deg;
    const float integral_limit = controller->angle_pid.i > 0.001f
        ? controller->config.output_limit / controller->angle_pid.i
        : controller->config.output_limit;
    controller->integral = clampf(
        controller->integral + (error * dt_s),
        -integral_limit,
        integral_limit);

    const float derivative = -balance_rate_dps;

    const float base_output =
        (controller->angle_pid.p * error) +
        (controller->angle_pid.i * controller->integral) +
        (controller->angle_pid.d * derivative);
    const float normalized_output = clampf(base_output / controller->config.output_limit, -1.0f, 1.0f);
    const float turn_bias = turn_command * controller->config.max_turn_bias;

    output->left_norm = clampf(normalized_output - turn_bias, -1.0f, 1.0f);
    output->right_norm = clampf(normalized_output + turn_bias, -1.0f, 1.0f);
    output->target_angle_deg = controller->current_target_angle_deg;
    output->speed_percent = fmaxf(fabsf(output->left_norm), fabsf(output->right_norm)) * 100.0f;
    output->armed = true;
    output->fall_detected = false;

    controller->previous_estimated_speed_norm = controller->estimated_speed_norm;
    const float raw_speed_norm = 0.5f * (output->left_norm + output->right_norm);
    controller->estimated_speed_norm +=
        speed_estimate_alpha(dt_s) * (raw_speed_norm - controller->estimated_speed_norm);
}
