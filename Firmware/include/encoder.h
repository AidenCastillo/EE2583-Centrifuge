// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef ENCODER_H
#define ENCODER_H

#include <stdint.h>

// The live controller target and pending encoder setting are defined in main.c.
extern volatile unsigned char timer_100ms_ticks;

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#define ENCODER_DIRECTION       1  // Use -1 to reverse knob direction
#define ENCODER_EDGES_PER_CLICK 2  // Use 2 if two detents give one change
#define ENCODER_BUTTON_ACTIVE_LOW 1

#define ENCODER_TIME_STEP       10    //  10 seconds per click
#define ENCODER_MAX_TIME        3600  //  60 minutes max

#define ENCODER_ONE_CLK_MASK  ((1 << 4))
#define ENCODER_ONE_DT_MASK  ((1 << 5))
#define ENCODER_TWO_CLK_MASK  ((1 << 0))
#define ENCODER_TWO_DT_MASK  ((1 << 2))

typedef struct {
    // Hardware mapping
    volatile unsigned char *clk_port;
    uint8_t clk_mask;
    volatile unsigned char *dt_port;
    uint8_t dt_mask;
    
    // State tracking
    uint8_t previous;
    int8_t partial;
    volatile uint8_t isr_count;
    uint8_t last_count;
} Encoder;

// Expose instances if needed, or keep internal and use IDs
typedef enum {
    ENC_RPM = 0,
    ENC_TIME = 1
} EncoderID;

// Call ONCE, after clockAndpin_config(), with global interrupts still off.
void encoder_init(void);

// Called by the existing ISR. No delays, printing, or PWM changes here.
void encoder_isr(void);

// Call every main-loop pass, outside the once-per-second block.
// Returns the number of completed detents since the previous call.
uint8_t encoder_update(EncoderID id);

// Returns one event for each press, even if the button remains held.
uint8_t encoder_confirm_pressed(void);

#endif
