#include <stdint.h>
#include "state.h"
#include "main.h"

void config_set_speed(uint16_t value) {
    edit_config.target_rpm = value;
}

void config_set_duration(uint16_t value) {
    edit_config.duration_s = value;
}

uint16_t config_get_speed() {
    return edit_config.target_rpm;
}

uint16_t config_get_duration() {
    return edit_config.duration_s;
}

uint16_t active_get_speed() {
    return active_config.target_rpm;
}

uint16_t active_get_duration() {
    return active_config.duration_s;
}

void centrifuge_start() {
    active_config = edit_config;
    centrifuge_state = CENTRIFUGE_RUNNING;
}

void centrifuge_stop() {
    active_config.target_rpm = 0;
    active_config.duration_s = 0;
    centrifuge_state = CENTRIFUGE_IDLE;
}
