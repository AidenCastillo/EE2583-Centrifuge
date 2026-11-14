"""Check shared run configuration and countdown display."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = r"""
#include <assert.h>
#include <string.h>
struct { unsigned char GIE; } INTCONbits;
volatile unsigned long time_remaining_s;
#include "state.c"
#define I2C_OLED_H
static char shown[22];
static void OLED_PrintCentered(unsigned char addr, unsigned char page, const char *text) {
    assert(addr == 0x3c && page == 0); strcpy(shown, text);
}
#include "time_encoder_display.h"
int main(void) {
    INTCONbits.GIE = 1;
    config_set_duration(60);
    time_encoder_display(0x3c, config_get_duration());
    assert(strcmp(shown, "TIME 60 s") == 0);
    centrifuge_start();
    time_remaining_s = active_get_duration();
    time_encoder_display(0x3c, config_get_duration());
    assert(strcmp(shown, "LEFT 60 s") == 0 && INTCONbits.GIE == 1);
    time_remaining_s = 59;
    config_set_duration(90);
    INTCONbits.GIE = 0;
    time_encoder_display(0x3c, config_get_duration());
    assert(strcmp(shown, "LEFT 59 s") == 0 && INTCONbits.GIE == 0);
    assert(active_get_duration() == 60);
    centrifuge_stop();
    time_encoder_display(0x3c, config_get_duration());
    assert(strcmp(shown, "TIME 90 s") == 0);
    centrifuge_start();
    assert(active_get_duration() == 90);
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
    print("Shared run configuration and countdown display checks passed")
