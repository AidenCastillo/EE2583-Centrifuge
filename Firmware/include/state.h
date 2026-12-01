// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef STATE_H
#define STATE_H

#include <stdint.h>

struct RunConfig {
    uint16_t target_rpm;
    uint16_t duration_s;
};

extern struct RunConfig edit_config;
extern struct RunConfig active_config;

typedef enum {
    CENTRIFUGE_IDLE,
    CENTRIFUGE_RUNNING,
    CENTRIFUGE_COMPLETE,
    CENTRIFUGE_FAULT
} CentrifugeState;

extern CentrifugeState centrifuge_state;

void config_set_speed(uint16_t value);
void config_set_duration(uint16_t value);
uint16_t config_get_speed(void);
uint16_t config_get_duration(void);

uint16_t active_get_speed(void);
uint16_t active_get_duration(void);

void centrifuge_start(void);
void centrifuge_stop(void);
void centrifuge_reset(void);

#endif // STATE_H
