// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#include <stdint.h>
#include "state.h"

struct RunConfig edit_config = {1000U, 60U};
struct RunConfig active_config = {0U, 0U};
CentrifugeState centrifuge_state = CENTRIFUGE_IDLE;

void config_set_speed(uint16_t value) {
    edit_config.target_rpm = value;
}

void config_set_duration(uint16_t value) {
    edit_config.duration_s = value;
}

uint16_t config_get_speed(void) {
    return edit_config.target_rpm;
}

uint16_t config_get_duration(void) {
    return edit_config.duration_s;
}

uint16_t active_get_speed(void) {
    return active_config.target_rpm;
}

uint16_t active_get_duration(void) {
    return active_config.duration_s;
}

void centrifuge_start(void) {
    active_config = edit_config;
    centrifuge_state = CENTRIFUGE_RUNNING;
}

void centrifuge_stop(void) {
    centrifuge_state = CENTRIFUGE_IDLE;
}

void centrifuge_reset(void) {
    active_config.target_rpm = 0;
    active_config.duration_s = 0;
    centrifuge_state = CENTRIFUGE_IDLE;
}
