#ifndef ENCODER_H
#define ENCODER_H

#include <xc.h>
#include "quadrature.h"

// The live controller target and pending encoder setting are defined in main.c.
extern unsigned int target_rpm;
extern unsigned int encoder_target_rpm;
extern volatile unsigned char timer_100ms_ticks;

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#ifndef ENCODER_DIRECTION
#define ENCODER_DIRECTION      -1  // Use -1 to reverse knob direction
#endif
#ifndef ENCODER_EDGES_PER_CLICK
#define ENCODER_EDGES_PER_CLICK 4  // Use 2 if two detents give one change
#endif
#define ENCODER_BUTTON_ACTIVE_LOW 1

static QuadratureDecoder speed_decoder = {0};
static unsigned char encoder_button_latched = 0;
static unsigned char encoder_button_sample = 0;
static unsigned char encoder_button_stable = 0;
static unsigned char encoder_button_samples = 0;

static unsigned char encoder_read(void) {
    unsigned char clk = (PORTA >> 4) & 1;
    unsigned char dt  = (PORTB >> 5) & 1;

    // State numbers: 0 = 00, 1 = 01, 2 = 10, 3 = 11.
    if (clk == 0 && dt == 0) {
        return 0;
    } else if (clk == 0 && dt == 1) {
        return 1;
    } else if (clk == 1 && dt == 0) {
        return 2;
    } else {
        return 3;
    }
}

// Call ONCE, after clockAndpin_config(), with global interrupts still off.
static void encoder_init(void) {
    // Digital inputs. Keep SW as an input because it is already wired.
    ANSELA &= ~(1 << 4);
    ANSELB &= ~(1 << 5);
    ANSELC &= ~(1 << 0);
    TRISA  |=  (1 << 4); // CLK: RA4
    TRISB  |=  (1 << 5); // DT:  RB5
    TRISC  |=  (1 << 0); // SW: RC0 confirm button
    WPUCbits.WPUC0 = 1;   // Keep the active-low button released when open.
    OPTION_REGbits.nWPUEN = 0;

    quadrature_init(&speed_decoder, encoder_read());
    IOCAF &= ~(1 << 4);
    IOCBF &= ~(1 << 5);

    // Detect rising AND falling edges. Preserve the RA5 tach settings.
    IOCAP |= (1 << 4);
    IOCAN |= (1 << 4);
    IOCBP |= (1 << 5);
    IOCBN |= (1 << 5);
    INTCONbits.IOCIE = 1;
}

// Called by the existing ISR. No delays, printing, or PWM changes here.
static void encoder_isr(void) {
    IOCAF &= ~(1 << 4);
    IOCBF &= ~(1 << 5);
    quadrature_sample(&speed_decoder, encoder_read(), ENCODER_EDGES_PER_CLICK);
}
// Call every main-loop pass, outside the once-per-second block.
// Returns the number of completed detents since the previous call.
static int encoder_update(void) {
    int clicks = quadrature_consume(&speed_decoder);
    long next_target;

    // Leave the live target alone when there is no movement.
    if (clicks == 0) {
        return 0;
    }

    next_target = (long)encoder_target_rpm
                + (long)clicks * ENCODER_RPM_STEP
                              * ENCODER_DIRECTION;

    if (next_target < 0) {
        next_target = 0;
    } else if (next_target > ENCODER_MAX_RPM) {
        next_target = ENCODER_MAX_RPM;
    }

    encoder_target_rpm = (unsigned int)next_target;
    return clicks;
}

// Returns one event for each press, even if the button remains held.
static unsigned char encoder_confirm_pressed(void) {
    unsigned char pressed;

    // Sample the button at the 100 ms timer cadence to reject encoder noise.
    if (timer_100ms_ticks == encoder_button_sample) {
        return 0;
    }
    encoder_button_sample = timer_100ms_ticks;

    pressed = (PORTC & (1 << 0)) == 0;

#if !ENCODER_BUTTON_ACTIVE_LOW
    pressed = !pressed;
#endif

    if (pressed == encoder_button_stable) {
        encoder_button_samples = 0;
    } else {
        encoder_button_samples++;
        if (encoder_button_samples >= 2) {
            encoder_button_stable = pressed;
            encoder_button_samples = 0;
            if (encoder_button_stable && !encoder_button_latched) {
                encoder_button_latched = 1;
                return 1;
            }
        }
    }

    if (!pressed) {
        encoder_button_latched = 0;
    }

    return 0;
}

#endif
