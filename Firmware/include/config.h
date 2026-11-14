#ifndef CONFIG_H
#define CONFIG_H
// File used to configure the code based on macros.

// 1 = compact time / set RPM / measured RPM; 0 = original detailed screens.
#ifndef OLED_COMPACT_UI
#define OLED_COMPACT_UI 1
#endif

// Timing knob only: use 1 or -1 to reverse its direction.
#ifndef TIME_ENCODER_DIRECTION
#define TIME_ENCODER_DIRECTION 1
#endif

#define OLED
#define DEBUG
#define BENCHMARK
#define NATIVE_TESTING
#define FAN_PWM_INVERTED 1
/*Xtal Macro*/
#define _XTAL_FREQ 4000000.0    /*for 4mhz*/
#define ScanNum  1    //Set to 1 initially, then 4 pads

#endif // CONFIG_H
