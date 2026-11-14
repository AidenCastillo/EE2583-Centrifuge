#ifndef ENCODER_H
#define ENCODER_H

#include <stdint.h>
#include "config.h"

// The shared timer cadence is defined in main.c.
extern volatile unsigned char timer_100ms_ticks;

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#ifndef ENCODER_DIRECTION
#define ENCODER_DIRECTION       1  // Use -1 to reverse knob direction
#endif
#ifndef ENCODER_EDGES_PER_CLICK
#define ENCODER_EDGES_PER_CLICK 2  // Use 2 if two detents give one change
#endif
#define ENCODER_BUTTON_ACTIVE_LOW 1

// Call ONCE, after clockAndpin_config(), with global interrupts still off.
void encoder_init(void);

// Called by the existing ISR. No delays, printing, or PWM changes here.
void encoder_isr(void);

// Call every main-loop pass, outside the once-per-second block.
// Returns nonzero when completed detents changed the speed setting.
uint8_t encoder_update(void);

// Returns one event for each press, even if the button remains held.
uint8_t encoder_confirm_pressed(void);

// TIME_ENCODER_DIRECTION is configured in config.h, independently of speed/PWM.
#define TIME_ENCODER_EDGES_PER_CLICK  4 // Use 2 if two detents give one change.
#define TIME_ENCODER_STEP_S           5
#define TIME_ENCODER_MIN_S           30
#define TIME_ENCODER_MAX_S          120
#define TIME_ENCODER_PIN_MASK      0x05 // CLK RA0, DT RA2

#if (TIME_ENCODER_DIRECTION != 1) && (TIME_ENCODER_DIRECTION != -1)
#error "TIME_ENCODER_DIRECTION must be 1 or -1"
#endif
#if TIME_ENCODER_STEP_S <= 0 || TIME_ENCODER_MIN_S < 1 || TIME_ENCODER_MAX_S < TIME_ENCODER_MIN_S
#error "Invalid timing encoder limits"
#endif
#if ((TIME_ENCODER_MAX_S - TIME_ENCODER_MIN_S) % TIME_ENCODER_STEP_S) != 0
#error "Timing encoder range must contain whole steps"
#endif

// Second knob: RA0 CLK / RA2 DT. Duration uses the shared run configuration.
void time_encoder_isr(void);
unsigned char time_encoder_update(void);

#endif
