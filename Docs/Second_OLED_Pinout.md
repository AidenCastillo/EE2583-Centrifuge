# Second OLED branch pinout

Firmware baseline: `second-oled` at `6bfadd5`. MCU: Microchip PIC16F1829. Physical pin numbers are listed for both 20-pin package layouts. This sheet describes the firmware assignments. Board connector numbering, module supply voltages, and the physical wiring were not verified.

## PIC16F1829 connections

| PDIP / SOIC / SSOP | QFN / UQFN | PIC pin | Firmware function |
| ---: | ---: | --- | --- |
| 1 | 18 | VDD | PIC supply |
| 2 | 19 | RA5 | Fan tachometer input, rising-edge interrupt |
| 3 | 20 | RA4 | RPM encoder CLK / A |
| 4 | 1 | RA3 / MCLR / VPP | Reset and ICSP programming voltage |
| 5 | 2 | RC5 | PIC UART RX ← adapter TX |
| 6 | 3 | RC4 | PIC UART TX → adapter RX |
| 7 | 4 | RC3 | Fan control, CCP2 active-high PWM at 1 kHz |
| 8 | 5 | RC6 | LED output initialized high |
| 9 | 6 | RC7 | GPIO output initialized low, no application function |
| 10 | 7 | RB7 | Stop / brake input, active low. Provide a defined high idle level through the switch circuit or an external pull-up. |
| 11 | 8 | RB6 | I²C SCL → mux upstream SCL |
| 12 | 9 | RB5 | RPM encoder DT / B |
| 13 | 10 | RB4 | I²C SDA ↔ mux upstream SDA |
| 14 | 11 | RC2 | GPIO output initialized low, no application function |
| 15 | 12 | RC1 | GPIO output initialized low, no application function |
| 16 | 13 | RC0 | RPM encoder push switch to ground, active low with internal pull-up |
| 17 | 14 | RA2 | Timer encoder DT / B |
| 18 | 15 | RA1 / ICSPCLK | Speed-in-range output, also ICSP clock |
| 19 | 16 | RA0 / ICSPDAT | Timer encoder CLK / A, also ICSP data |
| 20 | 17 | VSS | Ground |

Leave the timer encoder push switch disconnected. Verify that the encoder modules provide a defined idle level for CLK and DT. The firmware only enables an internal pull-up for RC0. UART runs at 9600 baud, 8N1. Connect adapter ground to PIC ground and use compatible logic levels. Keep shared ICSP signals RA0 and RA1 accessible for programming. [Microchip PIC16F1829 datasheet, figures 3–4 and table 2](https://www.microchip.com/content/dam/mchp/documents/OTH/ProductDocuments/DataSheets/40001440E.pdf)

The GPIO assignments above follow initialization and runtime behavior. Encoder initialization sets RA0 and RA2 as inputs after the initial UART setup drives them high. The branch drives the speed status on RA1 and initializes RC6 high. RC2 has no LED control in this branch.

## Dual OLED wiring

| Connection | SDA | SCL | 7-bit address |
| --- | --- | --- | --- |
| PIC to TCA9548A upstream bus | RB4 → SDA | RB6 → SCL | Mux `0x70` |
| TCA9548A channel 0 to RPM / PWM OLED | SD0 → OLED SDA | SC0 → OLED SCL | OLED `0x3C` |
| TCA9548A channel 1 to timer OLED | SD1 → OLED SDA | SC1 → OLED SCL | OLED `0x3C` |

The PIC runs I²C at 100 kHz and selects one mux channel at a time. Set the mux address straps A0, A1, and A2 low for `0x70`. Keep its active-low RESET pulled high. Share ground across the PIC, mux, and both OLEDs. Use supply and pull-up voltages compatible with each device. Check for existing pull-ups on the upstream bus and each downstream channel before adding resistors. [TI TCA9548A datasheet](https://www.ti.com/lit/ds/symlink/tca9548a.pdf)

Firmware references: [main loop and display routing](../Firmware/main.c), [I²C setup](../Firmware/include/i2c.c), [encoder setup](../Firmware/include/encoder.c), [GPIO and UART setup](../Firmware/include/uart.c), and [PWM setup](../Firmware/include/pwm.h).
