#ifndef STATE_H
#define STATE_H

#include <stdint.h>

struct RunConfig {
    uint16_t target_rpm;
    uint16_t duration_s;
};

struct RunConfig edit_config;    // knobs/UART modify this
struct RunConfig active_config;  // latched when START is accepted

typedef enum {
    CENTRIFUGE_IDLE,
    CENTRIFUGE_RUNNING,
    CENTRIFUGE_COMPLETE,
    CENTRIFUGE_FAULT
} CentrifugeState;

void config_set_speed(uint16_t value);
void config_set_duration(uint16_t value);
uint16_t config_get_speed();
uint16_t config_get_duration();

uint16_t active_get_speed();
uint16_t active_get_duration();

void centrifuge_start();
void centrifuge_stop();

#endif // STATE_H
