"""Exercise the actual OLED renderer over a mocked I2C transport."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned char screen[8][128], transaction[256];
static unsigned int used, column, page, scroll_disabled;
unsigned char CCPR2L, CCP2CON;
unsigned int rpm = 2450;
static void i2c_Start(void) { used = 0; }
static void i2c_Address(unsigned char address, unsigned char write) {
    assert(address == 0x3c && write == 0);
}
static void i2c_Write(unsigned char byte) {
    assert(used < sizeof(transaction)); transaction[used++] = byte;
}
static void i2c_Stop(void) {
    if (transaction[0] == 0) {
        if (used == 2 && transaction[1] == 0x2e) scroll_disabled++;
        if (used == 4 && (transaction[1] & 0xf8) == 0xb0) {
            page = transaction[1] & 7;
            column = (transaction[2] & 15) | ((transaction[3] & 15) << 4);
        }
    } else {
        assert(transaction[0] == 0x40);
        for (unsigned int i = 1; i < used; ++i) {
            assert(page < 8 && column < 128); // Fail on any wrap/overrun.
            screen[page][column++] = transaction[i];
        }
    }
}
#include "i2c_OLED.h"
struct { unsigned char GIE; } INTCONbits;
volatile unsigned long time_remaining_s;
#include "state.c"
#include "time_encoder_display.h"

static void expect_text(unsigned int row, unsigned int col, const char *text) {
    for (; *text; ++text, col += 6) {
        assert(col + 6 <= 128);
        assert(memcmp(&screen[row][col], Font5x7[(unsigned char)*text - 32], 5) == 0);
        assert(screen[row][col + 5] == 0);
    }
}
#if OLED_COMPACT_UI
static void expect_centered(unsigned int row, const char *text) {
    char expected[19]; memset(expected, ' ', 18); expected[18] = 0;
    unsigned int length = (unsigned int)strlen(text);
    if (length > 18) length = 18;
    memcpy(expected + (18 - length) / 2, text, length);
    expect_text(row, 10, expected);
    assert(column == 128);
    for (unsigned int col = 0; col < 128; ++col)
        if (col < 10 || col >= 118) assert(screen[row][col] == 0);
}
#endif
int main(void) {
    I2C_OLED_Init(0x3c); assert(scroll_disabled == 1);
    OLED_Clear(0x3c);
#if OLED_COMPACT_UI
    memset(screen[0], 0xff, sizeof(screen[0])); // Stale pixels across the whole row.
    time_encoder_display(0x3c, 120); expect_centered(0, "TIME 120");
    centrifuge_state = CENTRIFUGE_RUNNING;
    time_remaining_s = 120;
    time_encoder_display(0x3c, 120); expect_centered(0, "LEFT 120");
    time_remaining_s = 99;
    time_encoder_display(0x3c, 120); expect_centered(0, "LEFT 99");
    time_remaining_s = 9;
    time_encoder_display(0x3c, 120); expect_centered(0, "LEFT 9");
    time_remaining_s = 0;
    time_encoder_display(0x3c, 120); expect_centered(0, "LEFT 0");
    centrifuge_state = CENTRIFUGE_IDLE;
    time_encoder_display(0x3c, 120); expect_centered(0, "TIME 120");
    OLED_PrintCentered(0x3c, 0, "LEFT 9"); expect_centered(0, "LEFT 9");
    OLED_PrintCentered(0x3c, 0, "LEFT 0"); expect_centered(0, "LEFT 0");
    OLED_PrintCentered(0x3c, 0, "123456789012345678901234");
    expect_centered(0, "123456789012345678901234");
    display_Encoder_Setting(0x3c, 4500, 1000); expect_centered(6, "CLICK TO SET");
    display_RPM_Display(0x3c, 4500, 2450); expect_centered(6, "");
    expect_text(2, 10, "   SET 4500 RPM   ");
    expect_text(4, 10, "   NOW 2450 RPM   ");
    display_RPM_Display(0x3c, 0, 0); expect_centered(6, "");
    expect_text(2, 10, "   SET    0 RPM   ");
#else
    display_RPM_Display(0x3c, 4500, 2450);
    expect_text(2, 0, "TARGET:  4500 RPM");
    expect_text(4, 0, "ACTUAL:  2450 RPM");
    display_Encoder_Setting(0x3c, 1000, 4500);
    expect_text(6, 0, "PRESS TO CONFIRM ");
#endif
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="oled-layout-") as directory:
    root = Path(directory)
    (root / "test.c").write_text(SOURCE)
    for compact in (0, 1):
        subprocess.run([
            "cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
            # Legacy PWM arithmetic assumes PIC's 16-bit unsigned int; host
            # GCC's wider type reports an unrelated existing format warning.
            *([] if compact else ["-Wno-format-overflow"]),
            f"-DOLED_COMPACT_UI={compact}", "-I", str(ROOT / "include"),
            str(root / "test.c"), "-o", str(root / "test"),
        ], check=True)
        subprocess.run([str(root / "test")], check=True)
        print(f"OLED glyph placement and bounds passed (compact {compact})")
