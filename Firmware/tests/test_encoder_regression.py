"""Compare shared-driver behavior with the saved pre-refactor implementations."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MOCK = r"""
#ifndef MOCK_XC_H
#define MOCK_XC_H
unsigned char PORTA, PORTB, PORTC, ANSELA, ANSELB, ANSELC;
unsigned char TRISA, TRISB, TRISC, WPUA, IOCAF, IOCBF, IOCAP, IOCAN, IOCBP, IOCBN;
struct { unsigned char nWPUEN; } OPTION_REGbits;
struct { unsigned char GIE, IOCIE; } INTCONbits;
struct { unsigned char WPUC0; } WPUCbits;
struct { unsigned char IOCAF0, IOCAF2; } IOCAFbits;
#endif
"""
SOURCE = r"""
#include <assert.h>
#include <string.h>
#define I2C_OLED_H
static char displayed[22];
static void I2C_OLED_Pos(unsigned char a, unsigned char p, unsigned char c) {
    assert(a == 0x3c && p == 1 && c == 0);
}
static void OLED_PrintString(unsigned char a, const char *s) {
    assert(a == 0x3c); strcpy(displayed, s);
}
#include "encoder.c"
#include "time_encoder_display.h"
#include "original_speed.h"
#include "original_time.h"
#include "state.c"
#define encoder_target_rpm edit_config.target_rpm
#define active_duration_s edit_config.duration_s
unsigned int target_rpm, original_encoder_target_rpm;
volatile unsigned char timer_100ms_ticks, is_running;
volatile unsigned long time_remaining_s;
unsigned long original_active_duration_s = 60;

static void compare_speed(void) {
    assert(encoder_update() == (uint8_t)original_encoder_update());
    assert(encoder_target_rpm == original_encoder_target_rpm);
    assert(target_rpm == 1234); // Neither version commits the controller target.
}
int main(void) {
    target_rpm = 1234;
    // Every eight-sample trace from every initial state, including invalid
    // transitions, no movement and bounce, compared against the old decoder.
    for (unsigned int initial = 0; initial < 4; ++initial) {
        for (unsigned long trace = 0; trace < 65536; ++trace) {
            PORTA = (unsigned char)((initial >> 1) << 4);
            PORTB = (unsigned char)((initial & 1) << 5);
            encoder_init(); original_encoder_init();
            original_encoder_count = original_encoder_last_count = 0;
            original_encoder_partial = 0;
            encoder_target_rpm = original_encoder_target_rpm = 2200;
            unsigned long states = trace;
            for (int i = 0; i < 8; ++i) {
                unsigned char state = states & 3; states >>= 2;
                PORTA = (unsigned char)((state >> 1) << 4);
                PORTB = (unsigned char)((state & 1) << 5);
                encoder_isr(); original_encoder_isr();
                compare_speed();
            }
        }
    }
    // Long rotations exercise both rollover directions and RPM clamps.
    for (int reverse = 0; reverse < 2; ++reverse) {
        const unsigned char forward[] = {2, 3, 1, 0};
        const unsigned char backward[] = {1, 3, 2, 0};
        for (int click = 0; click < 600; ++click) {
            for (int i = 0; i < 4; ++i) {
                unsigned char state = reverse ? backward[i] : forward[i];
                PORTA = (unsigned char)((state >> 1) << 4);
                PORTB = (unsigned char)((state & 1) << 5);
                encoder_isr(); original_encoder_isr();
            }
            if (click % 7 == 0) compare_speed();
        }
        compare_speed();
    }
    // Compare button events with holds, short pulses, and repeated samples
    // within a tick. No changes to the pre-existing debounce behavior.
    unsigned long random = 42;
    for (int i = 0; i < 10000; ++i) {
        random = (random * 1664525UL + 1013904223UL) & 0xffffffffUL;
        PORTC = (unsigned char)((random >> 12) & 1);
        if (i % 3 == 0) timer_100ms_ticks = (timer_100ms_ticks + 1) % 10;
        assert(encoder_confirm_pressed() == original_encoder_confirm_pressed());
    }
    // Interleave both knobs and run transitions. Timing behavior must match
    // the old implementation and timing updates must not disturb speed state.
    PORTA = 0; time_encoder_init(); original_time_encoder_init();
    for (int i = 0; i < 100000; ++i) {
        random = (random * 1664525UL + 1013904223UL) & 0xffffffffUL;
        unsigned char state = (random >> 12) & 3;
        is_running = (unsigned char)((i / 137) & 1);
        centrifuge_state = is_running ? CENTRIFUGE_RUNNING : CENTRIFUGE_IDLE;
        PORTA = (unsigned char)(((state >> 1) & 1) | ((state & 1) << 2));
        time_encoder_isr(); original_time_encoder_isr();
        if (i % 5 == 0) {
            assert(time_encoder_update() == original_time_encoder_update());
            assert(active_duration_s == original_active_duration_s);
        }
        state = (random >> 16) & 3;
        PORTA = (unsigned char)((PORTA & 5) | ((state >> 1) << 4));
        PORTB = (unsigned char)((state & 1) << 5);
        encoder_isr(); original_encoder_isr();
        if (i % 7 == 0) compare_speed();
    }
    time_encoder_update(); time_encoder_display(0x3c, active_duration_s);
    char new_display[22]; strcpy(new_display, displayed);
    original_time_encoder_service(0x3c);
    assert(active_duration_s == original_active_duration_s);
    // The current label erases the old seconds suffix with spaces.
    displayed[strlen(displayed) - 1] = ' ';
    assert(strcmp(new_display, displayed) == 0);
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="encoder-regression-") as directory:
    root = Path(directory)
    (root / "xc.h").write_text(MOCK)
    (root / "test.c").write_text(SOURCE)
    time = (ROOT / "tests/fixtures/time_encoder_before_shared.h").read_text()
    time = time.replace("TIME_ENCODER_", "ORIGINAL_TIME_ENCODER_")
    time = time.replace("time_encoder_", "original_time_encoder_")
    time = time.replace("active_duration_s", "original_active_duration_s")
    (root / "original_time.h").write_text(time)
    speed = (ROOT / "tests/fixtures/encoder_before_shared.h").read_text()
    speed = speed.replace("ENCODER_", "ORIGINAL_ENCODER_")
    speed = speed.replace("encoder_", "original_encoder_")
    for direction in (-1, 1):
        for edges in (2, 4):
            original = re.sub(r"(#define ORIGINAL_ENCODER_DIRECTION)\s+-?\d+",
                              rf"\g<1> {direction}", speed)
            original = re.sub(r"(#define ORIGINAL_ENCODER_EDGES_PER_CLICK)\s+\d+",
                              rf"\g<1> {edges}", original)
            (root / "original_speed.h").write_text(original)
            subprocess.run([
                "cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                "-DOLED_COMPACT_UI=0",
                "-DTIME_ENCODER_DIRECTION=-1",
                f"-DENCODER_DIRECTION={direction}", f"-DENCODER_EDGES_PER_CLICK={edges}",
                "-I", str(root), "-I", str(ROOT / "include"),
                str(root / "test.c"), "-o", str(root / "test"),
            ], check=True)
            subprocess.run([str(root / "test")], check=True)
            print(f"Original/shared regression passed: direction {direction:+d}, edges {edges}")
