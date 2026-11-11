#ifndef ENCODER_H
#define ENCODER_H

#include <stdint.h>

// The live controller target and pending encoder setting are defined in main.c.
extern unsigned int encoder_target_rpm;
extern volatile unsigned char timer_100ms_ticks;

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#define ENCODER_DIRECTION       1  // Use -1 to reverse knob direction
#define ENCODER_EDGES_PER_CLICK 2  // Use 2 if two detents give one change
#define ENCODER_BUTTON_ACTIVE_LOW 1

// Call ONCE, after clockAndpin_config(), with global interrupts still off.
void encoder_init(void);

// Called by the existing ISR. No delays, printing, or PWM changes here.
void encoder_isr(void);

// Call every main-loop pass, outside the once-per-second block.
// Returns the number of completed detents since the previous call.
uint8_t encoder_update(void);

// Returns one event for each press, even if the button remains held.
uint8_t encoder_confirm_pressed(void);

#endif
