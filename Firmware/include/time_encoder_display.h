#ifndef TIME_ENCODER_DISPLAY_H
#define TIME_ENCODER_DISPLAY_H

#include <stdio.h>
#include "config.h"
#include "state.h"
#include "i2c_OLED.h"

// Display only: no GPIO reads, decoding, setting changes or run control.
// Compact mode uses page 0; detailed mode keeps the title on 0 and time on 1.
static void time_encoder_display(unsigned char oled_addr, unsigned long duration_s) {
    static unsigned long displayed_duration = 0;
    char text[22];
#if OLED_COMPACT_UI
    extern volatile unsigned long time_remaining_s;
    static unsigned char displayed_running = 255;
    unsigned char running = centrifuge_state == CENTRIFUGE_RUNNING;
    if (running) {
        // Timer1 changes this multi-byte value. Snapshot it atomically on the
        // 8-bit PIC, then restore interrupts before formatting or I2C work.
        unsigned char saved_gie = INTCONbits.GIE;
        INTCONbits.GIE = 0;
        duration_s = time_remaining_s;
        INTCONbits.GIE = saved_gie;
    }
    if (displayed_duration == duration_s && displayed_running == running) return;
    displayed_running = running;
#else
    if (displayed_duration == duration_s) return;
#endif
    displayed_duration = duration_s;
#if OLED_COMPACT_UI
    sprintf(text, "TIME %lu s", duration_s);
    if (running) {
        text[0] = 'L'; text[1] = 'E'; text[2] = 'F'; text[3] = 'T';
    }
    OLED_PrintCentered(oled_addr, 0, text);
#else
    sprintf(text, "SET TIME:%10lu s", duration_s);
    I2C_OLED_Pos(oled_addr, 1, 0);
    OLED_PrintString(oled_addr, text);
#endif
}

#endif
