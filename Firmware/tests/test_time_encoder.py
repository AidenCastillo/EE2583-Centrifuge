"""Host checks for the actual timing encoder header, using mocked PIC registers.

Run: python3 tests/test_time_encoder.py
"""
from pathlib import Path
import subprocess
import tempfile

INCLUDE = Path(__file__).resolve().parents[1] / "include"
MOCK_XC = r"""
extern unsigned char PORTA, ANSELA, TRISA, WPUA, IOCAP, IOCAN;
struct { unsigned char nWPUEN; } OPTION_REGbits;
struct { unsigned char GIE, IOCIE; } INTCONbits;
struct { unsigned char IOCAF0, IOCAF2, IOCAF4, IOCAF5; } IOCAFbits;
"""
SOURCE = r"""
#include <assert.h>
#include <string.h>
#include "config.h"
#define I2C_OLED_H
static unsigned int draws;
static char last_text[22];
static void I2C_OLED_Pos(unsigned char addr, unsigned char page, unsigned char col) {
    assert(addr == 0x3c && page == (OLED_COMPACT_UI ? 0 : 1) && col == 0);
}
static void OLED_PrintString(unsigned char addr, const char *text) {
    assert(addr == 0x3c);
    draws++;
    strcpy(last_text, text);
}
#if OLED_COMPACT_UI
// Mock transport for these countdown/setting unit tests; actual centered glyph
// placement and byte bounds are covered by test_oled_layout.py.
static void OLED_PrintCentered(unsigned char addr, unsigned char page, const char *text) {
    I2C_OLED_Pos(addr, page, 0);
    OLED_PrintString(addr, text);
}
#endif
#include "time_encoder.h"
#include "time_encoder_display.h"
unsigned char PORTA, ANSELA, TRISA, WPUA, IOCAP, IOCAN;
volatile unsigned char is_running;
volatile unsigned long time_remaining_s;
unsigned long active_duration_s = 60;

static void edge(unsigned char state) {
    PORTA = (unsigned char)(((state >> 1) & 1) | ((state & 1) << 2));
    IOCAFbits.IOCAF0 = IOCAFbits.IOCAF2 = 1;
    time_encoder_isr();
}
static void click(int direction) {
    if (direction > 0) { edge(2); edge(3); edge(1); edge(0); }
    else { edge(1); edge(3); edge(2); edge(0); }
}
static void adjust(int direction) {
    click(direction * TIME_ENCODER_DIRECTION);
    time_encoder_update();
}
int main(void) {
    ANSELA = 255; IOCAP = IOCAN = 0x30;
    IOCAFbits.IOCAF4 = IOCAFbits.IOCAF5 = 1;
    time_encoder_init();
    assert((TRISA & 5) == 5 && (ANSELA & 5) == 0 && (WPUA & 5) == 5);
    assert(IOCAP == 0x35 && IOCAN == 0x35);
    assert(IOCAFbits.IOCAF4 && IOCAFbits.IOCAF5);
    adjust(1); assert(active_duration_s == 65);
    adjust(-1); assert(active_duration_s == 60);
    active_duration_s = 120; adjust(1); assert(active_duration_s == 30);
    adjust(-1); assert(active_duration_s == 120);
    for (int i = 0; i < 19; ++i) adjust(1);
    assert(active_duration_s == 120);
    active_duration_s = 60;
    // Bounce retraces its path without creating a detent.
    edge(2); edge(0); edge(2); edge(0);
    assert(!time_encoder_update() && active_duration_s == 60);
    // Invalid simultaneous channel changes discard incomplete movement.
    edge(3); edge(0);
    assert(!time_encoder_update() && active_duration_s == 60);
    for (int i = 0; i < 300; ++i) { adjust(1); adjust(-1); }
    assert(active_duration_s == 60); // Counter wrap in both directions.
    for (int i = 0; i < 4; ++i) click(TIME_ENCODER_DIRECTION);
    time_encoder_update(); assert(active_duration_s == 80);
    // A queued edit is dropped if START occurs before the next service call.
    click(TIME_ENCODER_DIRECTION);
    is_running = 1; time_encoder_update();
    for (int i = 0; i < 25; ++i) click(TIME_ENCODER_DIRECTION);
    time_encoder_update();
    is_running = 0; time_encoder_update();
    assert(active_duration_s == 80);
    adjust(1); assert(active_duration_s == 85);
    // Loading a remote duration alone does not clamp or rewrite it.
    active_duration_s = 999;
    time_encoder_update(); time_encoder_display(0x3c, active_duration_s); assert(active_duration_s == 999 && draws == 1);
    time_encoder_update(); time_encoder_display(0x3c, active_duration_s); assert(draws == 1);
    adjust(1); assert(active_duration_s == 30);
    time_encoder_update(); time_encoder_display(0x3c, active_duration_s); assert(draws == 2 && strstr(last_text, "30"));
#if OLED_COMPACT_UI
    // START redraws the label even when selection and remaining time agree.
    is_running = 1; time_remaining_s = 30; INTCONbits.GIE = 1;
    time_encoder_display(0x3c, active_duration_s);
    assert(draws == 3 && strstr(last_text, "LEFT") && INTCONbits.GIE == 1);
    time_encoder_display(0x3c, active_duration_s); assert(draws == 3);
    time_remaining_s = 29;
    time_encoder_display(0x3c, active_duration_s);
    assert(draws == 4 && strstr(last_text, "29") && active_duration_s == 30);
    // Reads preserve an already-disabled interrupt state, including at zero.
    INTCONbits.GIE = 0; time_remaining_s = 0;
    time_encoder_display(0x3c, active_duration_s);
    assert(draws == 5 && strstr(last_text, "LEFT") && INTCONbits.GIE == 0);
    is_running = 0;
    time_encoder_display(0x3c, active_duration_s);
    assert(draws == 6 && strstr(last_text, "TIME") && strstr(last_text, "30"));
#else
    is_running = 1; time_remaining_s = 29;
    time_encoder_display(0x3c, active_duration_s);
    assert(draws == 2 && strstr(last_text, "SET TIME"));
#endif
    assert(IOCAFbits.IOCAF4 && IOCAFbits.IOCAF5);
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="time-encoder-test-") as directory:
    root = Path(directory)
    # Single translation unit matches the firmware's header-based module style.
    (root / "xc.h").write_text(MOCK_XC)
    (root / "test.c").write_text(SOURCE)
    for layout, direction in ((0, -1), (0, 1), (1, -1), (1, 1)):
        subprocess.run([
            "cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
            f"-DTIME_ENCODER_DIRECTION={direction}", "-I", str(root),
            f"-DOLED_COMPACT_UI={layout}",
            "-I", str(INCLUDE), str(root / "test.c"), "-o", str(root / "test"),
        ], check=True)
        subprocess.run([str(root / "test")], check=True)
        print(f"Timing encoder checks passed (direction {direction:+d}, compact {layout})")
