"""Check spin-up gating and the display against the same run countdown."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = r"""
#include <assert.h>
#include <string.h>
struct { unsigned char GIE; } INTCONbits;
volatile unsigned char is_running;
volatile unsigned long time_remaining_s;
#include "run_timer.h"
#define I2C_OLED_H
static char shown[22];
static void OLED_PrintCentered(unsigned char addr, unsigned char page, const char *text) {
    assert(addr == 0x3c && page == 0); strcpy(shown, text);
}
#include "time_encoder_display.h"
static void ticks(unsigned int count) {
    while (count--) run_timer_tick_100ms();
}
int main(void) {
    ticks(100); assert(time_remaining_s == 0 && !run_timer_armed);
    INTCONbits.GIE = 1;
    run_timer_start(60);
    assert(is_running && !run_timer_armed && INTCONbits.GIE == 1);
    ticks(500); assert(time_remaining_s == 60);
    run_timer_check_speed(1000, 949); ticks(20); assert(!run_timer_armed);
    run_timer_check_speed(1000, 1051); assert(!run_timer_armed);
    run_timer_check_speed(0, 0); assert(!run_timer_armed);
    run_timer_check_speed(30, 0); assert(!run_timer_armed);
    time_encoder_display(0x3c, 60); assert(strcmp(shown, "LEFT 60 s") == 0);
    run_timer_check_speed(1000, 950); assert(run_timer_armed);
    ticks(9); assert(time_remaining_s == 60);
    ticks(1); assert(time_remaining_s == 59);
    time_encoder_display(0x3c, 60); assert(strcmp(shown, "LEFT 59 s") == 0);
    ticks(5); run_timer_check_speed(1000, 1000); ticks(5);
    assert(time_remaining_s == 58); // Repeated speed checks do not reset phase.
    run_timer_check_speed(1000, 400); ticks(10); assert(time_remaining_s == 57);
    run_timer_start(30); ticks(100); assert(time_remaining_s == 30 && !run_timer_armed);
    run_timer_check_speed(1000, 1050); ticks(9); assert(time_remaining_s == 30);
    ticks(1); assert(time_remaining_s == 29);
    is_running = 0; ticks(100); assert(time_remaining_s == 29);
    time_encoder_display(0x3c, 30); assert(strcmp(shown, "TIME 30 s") == 0);
    INTCONbits.GIE = 0; run_timer_start(1); assert(INTCONbits.GIE == 0);
    run_timer_check_speed(1000, 1000); assert(INTCONbits.GIE == 0);
    ticks(10); assert(time_remaining_s == 0);
    ticks(100); assert(time_remaining_s == 0);
    return 0;
}
"""
with tempfile.TemporaryDirectory(prefix="run-timer-test-") as directory:
    root = Path(directory)
    (root / "test.c").write_text(SOURCE)
    subprocess.run([
        "cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-DOLED_COMPACT_UI=1",
        "-I", str(ROOT / "include"), str(root / "test.c"), "-o", str(root / "test"),
    ], check=True)
    subprocess.run([str(root / "test")], check=True)
    print("Run timer spin-up, restart, stop, tick and countdown display checks passed")
