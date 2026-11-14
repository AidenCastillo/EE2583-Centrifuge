#ifndef TIME_ENCODER_H
#define TIME_ENCODER_H

#include <xc.h>
#include <stdio.h>
#include "i2c_OLED.h"

// Independent of the speed encoder direction and FAN_PWM_INVERTED.
#ifndef TIME_ENCODER_DIRECTION
#define TIME_ENCODER_DIRECTION       -1 // Set to 1 to reverse the timing knob.
#endif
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

extern volatile unsigned char is_running;
extern unsigned long active_duration_s;

static volatile unsigned char time_encoder_count = 0;
static volatile signed char time_encoder_partial = 0;
static unsigned char time_encoder_previous = 0;
static unsigned char time_encoder_last_count = 0;

static unsigned char time_encoder_read(void) {
    unsigned char pins = PORTA; // Sample both channels together.
    return (unsigned char)(((pins & 1) << 1) | ((pins >> 2) & 1));
}

// Call after clockAndpin_config(), before global interrupts are enabled.
static void time_encoder_init(void) {
    ANSELA &= (unsigned char)~TIME_ENCODER_PIN_MASK;
    TRISA |= TIME_ENCODER_PIN_MASK;
    WPUA |= TIME_ENCODER_PIN_MASK;
    OPTION_REGbits.nWPUEN = 0;
    time_encoder_count = 0;
    time_encoder_last_count = 0;
    time_encoder_partial = 0;
    time_encoder_previous = time_encoder_read();
    IOCAFbits.IOCAF0 = 0;
    IOCAFbits.IOCAF2 = 0;
    IOCAP |= TIME_ENCODER_PIN_MASK;
    IOCAN |= TIME_ENCODER_PIN_MASK;
    INTCONbits.IOCIE = 1;
}

// Called only for RA0/RA2 IOC flags. Never updates duration, PWM or OLED here.
static void time_encoder_isr(void) {
    unsigned char previous = time_encoder_previous;
    unsigned char current;
    IOCAFbits.IOCAF0 = 0;
    IOCAFbits.IOCAF2 = 0;
    current = time_encoder_read();
    time_encoder_previous = current;

    // Follow the pins while running, but discard movement rather than queue it.
    if (is_running) {
        time_encoder_partial = 0;
        return;
    }

    if ((previous == 0 && current == 2) ||
        (previous == 2 && current == 3) ||
        (previous == 3 && current == 1) ||
        (previous == 1 && current == 0)) {
        time_encoder_partial++;
    } else if ((previous == 0 && current == 1) ||
               (previous == 1 && current == 3) ||
               (previous == 3 && current == 2) ||
               (previous == 2 && current == 0)) {
        time_encoder_partial--;
    } else if (previous != current) {
        time_encoder_partial = 0; // Invalid two-bit jump: discard partial click.
    }

    if (time_encoder_partial >= TIME_ENCODER_EDGES_PER_CLICK) {
        time_encoder_count++;
        time_encoder_partial = 0;
    } else if (time_encoder_partial <= -TIME_ENCODER_EDGES_PER_CLICK) {
        time_encoder_count--;
        time_encoder_partial = 0;
    }
}

// Consume completed clicks each loop, including while running (no deferred edits).
// The existing START paths already copy active_duration_s into the countdown.
static unsigned char time_encoder_update(void) {
    unsigned char count = time_encoder_count;
    int clicks = (int)count - (int)time_encoder_last_count;
    long next;
    time_encoder_last_count = count;
    if (clicks > 127) clicks -= 256;
    else if (clicks < -128) clicks += 256;

    if (is_running) {
        unsigned char saved_gie = INTCONbits.GIE;
        INTCONbits.GIE = 0;
        time_encoder_partial = 0;
        INTCONbits.GIE = saved_gie;
        return 0;
    }
    if (clicks == 0) return 0;

    // Presets/UART may supply values outside this knob's range. Normalize only
    // on a physical edit; loading a preset alone retains existing behavior.
    if (active_duration_s < TIME_ENCODER_MIN_S) next = TIME_ENCODER_MIN_S;
    else if (active_duration_s > TIME_ENCODER_MAX_S) next = TIME_ENCODER_MAX_S;
    else next = (long)active_duration_s;
    next = TIME_ENCODER_MIN_S +
           ((next - TIME_ENCODER_MIN_S) / TIME_ENCODER_STEP_S) * TIME_ENCODER_STEP_S;
    next += (long)clicks * TIME_ENCODER_DIRECTION * TIME_ENCODER_STEP_S;
    while (next > TIME_ENCODER_MAX_S)
        next -= TIME_ENCODER_MAX_S - TIME_ENCODER_MIN_S + TIME_ENCODER_STEP_S;
    while (next < TIME_ENCODER_MIN_S)
        next += TIME_ENCODER_MAX_S - TIME_ENCODER_MIN_S + TIME_ENCODER_STEP_S;
    active_duration_s = (unsigned long)next;
    return 1;
}

// Page 1 is unused by the existing title and speed screens. Redraw only when
// the selected duration changes; no countdown reads or changes to other screens.
static void time_encoder_service(unsigned char oled_addr) {
    static unsigned long displayed_duration = 0;
    char text[22];
    time_encoder_update();
    if (displayed_duration == active_duration_s) return;
    displayed_duration = active_duration_s;
    sprintf(text, "SET TIME:%10lu s", active_duration_s);
    I2C_OLED_Pos(oled_addr, 1, 0);
    OLED_PrintString(oled_addr, text);
}

#endif
