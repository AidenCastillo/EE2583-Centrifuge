// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.

#include <xc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "include/main.h"
#include "include/config.h"
#include "include/i2c.h"
#include "include/i2c_OLED.h"
#include "include/pwm.h"
#include "include/uart.h"
#include "include/encoder.h"
#include "include/state.h"

// CONFIG1
#pragma config FOSC = INTOSC    // Oscillator Selection (INTOSC oscillator
#pragma config WDTE = OFF       // Watchdog Timer Enable (WDT disabled)
#pragma config PWRTE = OFF      // Power-up Timer Enable (PWRT disabled)
#pragma config MCLRE = ON       // MCLR Pin Function Select  MCLR
#pragma config CP = OFF         // Flash Program Memory Protect disabled
#pragma config CPD = OFF        // Data Memory Code Protection disabled
#pragma config BOREN = OFF      // Brown-out Reset disabled
#pragma config CLKOUTEN = OFF   // Clock Out disabled.
#pragma config IESO = OFF       // Internal/External Switchover disabled
#pragma config FCMEN = OFF      // Fail-Safe Clock Monitor Enable disabled

// CONFIG2
#pragma config WRT = OFF        // Flash Memory Self-Write Protection off
#pragma config PLLEN = OFF      // PLL Enable (4x PLL disabled)
#pragma config STVREN = ON      // Stack Overflow/Underflow Reset Enable 
#pragma config BORV = LO        // Brown-out Reset Voltage Selection low
#pragma config LVP = ON        // Low-Voltage Programming Enabled

#define OLED_ADDR 0x3C
#define TCA9548A_ADDR 0x70
#define OLED_RPM_CHANNEL 0
#define OLED_TIMER_CHANNEL 1
#define BUZZER_PHASE_TICKS 2
#define BUZZER_PULSE_COUNT 5
#define E_BRAKE_SCREEN_TICKS 30

// Timer1 preload value for 100ms interval @ 4MHz (with 1:2 Prescaler)
// 65536 - (100ms / (4 / 4MHz * 2)) = 65536 - 50000 = 15536 -> 0x3CB0
#define TMR1_PRELOAD_H 0x3C
#define TMR1_PRELOAD_L 0xB0
#define TACH_RPM_PER_PULSE_PER_100MS 300UL // Assumes two tach pulses per revolution.

// Fan pulse counter
volatile unsigned int fan_pulse_count = 0;
volatile unsigned int tach_elapsed_ticks = 0;
unsigned int rpm = 0;
#define ENCODER_DISPLAY_HOLD_TICKS 30
unsigned char encoder_display_hold_ticks = 0;

volatile unsigned char timer_100ms_ticks = 0;
volatile unsigned char tach_flag = 0; 

volatile unsigned long time_remaining_s = 0;
static volatile unsigned char buzzer_active = 0;
static volatile unsigned char buzzer_on = 0;
static volatile unsigned char buzzer_phase_ticks = 0;
static volatile unsigned char buzzer_pulses_remaining = 0;
static volatile unsigned char buzzer_lid_alarm = 0;
static volatile unsigned char ebrake_screen_ticks_remaining = 0;

static void buzzer_stop(void) {
    buzzer_active = 0;
    buzzer_on = 0;
    buzzer_phase_ticks = 0;
    buzzer_pulses_remaining = 0;
    buzzer_lid_alarm = 0;
    LATCbits.LATC2 = 0;
}

static void buzzer_start_sequence(unsigned char lid_alarm) {
    buzzer_stop();
    buzzer_pulses_remaining = BUZZER_PULSE_COUNT;
    buzzer_lid_alarm = lid_alarm;
    buzzer_on = 1;
    LATCbits.LATC2 = 1;
    buzzer_active = 1;
}

static unsigned char ebrake_screen_active(void) {
    return ebrake_screen_ticks_remaining > 0;
}

static void display_EBrake_Screen(unsigned char channel, const char *reason) {
    i2c_MuxSelect(TCA9548A_ADDR, channel);
    OLED_Clear(OLED_ADDR);
    I2C_OLED_Pos(OLED_ADDR, 0, 0);
    OLED_PrintString(OLED_ADDR, "E-BRAKE ACTIVE");
    I2C_OLED_Pos(OLED_ADDR, 2, 0);
    OLED_PrintString(OLED_ADDR, reason);
}

static void display_EBrake_Screens(void) {
    const char *reason = PORTBbits.RB7 == 0 ? "BRAKE INPUT" : "LID OPEN";
    display_EBrake_Screen(OLED_RPM_CHANNEL, reason);
    display_EBrake_Screen(OLED_TIMER_CHANNEL, reason);
}

static void initialize_OLED(unsigned char channel, const char *startup_text) {
    i2c_MuxSelect(TCA9548A_ADDR, channel);
    I2C_OLED_Init(OLED_ADDR);
    OLED_Clear(OLED_ADDR);
    I2C_OLED_Pos(OLED_ADDR, 0, 0);
    OLED_PrintString(OLED_ADDR, startup_text);
}

static void display_Timer_Screen(unsigned char force_refresh) {
#if MAGNET_SWITCH_TEST
    static unsigned char last_lid_state = 0xFF;
    unsigned char lid_closed = PORTCbits.RC1 == 0;

    if (!force_refresh && last_lid_state == lid_closed) {
        return;
    }

    i2c_MuxSelect(TCA9548A_ADDR, OLED_TIMER_CHANNEL);
    OLED_Clear(OLED_ADDR);
    I2C_OLED_Pos(OLED_ADDR, 0, 0);
    OLED_PrintString(OLED_ADDR, "MAGNET SWITCH");
    I2C_OLED_Pos(OLED_ADDR, 2, 0);
    OLED_PrintString(OLED_ADDR, lid_closed ? "LID CLOSED" : "LID OPEN");
    last_lid_state = lid_closed;
#else
    (void)force_refresh;
    i2c_MuxSelect(TCA9548A_ADDR, OLED_TIMER_CHANNEL);
    display_Timer_Display(OLED_ADDR, time_remaining_s, config_get_duration());
#endif
}

static void display_Screens(void) {
    static unsigned char ebrake_screen_was_shown = 0;

    if (ebrake_screen_active()) {
        display_EBrake_Screens();
        ebrake_screen_was_shown = 1;
        return;
    }

    if (ebrake_screen_was_shown) {
        initialize_OLED(OLED_RPM_CHANNEL, "--- RPM / PWM ---");
        initialize_OLED(OLED_TIMER_CHANNEL, "--- TIMER ---");
        ebrake_screen_was_shown = 0;
    }

    i2c_MuxSelect(TCA9548A_ADDR, OLED_RPM_CHANNEL);
    display_RPM_Display(OLED_ADDR, config_get_speed(), rpm, time_remaining_s);

    display_Timer_Screen(1);
}

static void update_safety_display(void) {
    static unsigned char displayed_safety_state = 0xFF;
    unsigned char safety_active = ebrake_screen_active();

    if (safety_active != displayed_safety_state) {
        display_Screens();
        displayed_safety_state = safety_active;
    }
}

static void reset_tach_measurement(void) {
    unsigned char interrupts_were_enabled = INTCONbits.GIE;
    INTCONbits.GIE = 0;
    fan_pulse_count = 0;
    tach_elapsed_ticks = 0;
    tach_flag = 0;
    INTCONbits.GIE = interrupts_were_enabled;
    rpm = 0;
}

static void update_fan_power(void) {
    static unsigned char previous_brake_active = 0;
    unsigned char brake_active = PORTBbits.RB7 == 0;

    if (brake_active && !previous_brake_active) {
        ebrake_screen_ticks_remaining = E_BRAKE_SCREEN_TICKS;
    }
    previous_brake_active = brake_active;

    if (brake_active) {
        centrifuge_stop();
        fan_emergency_stop();
        buzzer_stop();
        return;
    }

    if (centrifuge_state == CENTRIFUGE_RUNNING && PORTCbits.RC1 != 0) {
        centrifuge_stop();
        fan_emergency_stop();
        ebrake_screen_ticks_remaining = E_BRAKE_SCREEN_TICKS;
        buzzer_start_sequence(1);
        return;
    }

    if (centrifuge_state != CENTRIFUGE_COMPLETE &&
        buzzer_active && !buzzer_lid_alarm) {
        buzzer_stop();
    }

    set_fan_power(centrifuge_state == CENTRIFUGE_RUNNING);
}

void timer1_init(void) {
    // T1CON: Clock source Fosc/4 (1MHz), 1:2 Prescaler (500kHz ticker), Timer1 ON
    T1CON = 0x11; 
    
    // Load preload values for 100ms interval
    TMR1H = TMR1_PRELOAD_H;
    TMR1L = TMR1_PRELOAD_L;
    
    // Clear Timer1 Flag and Enable Timer1 Interrupt
    PIR1bits.TMR1IF = 0;
    PIE1bits.TMR1IE = 1;
}

void __interrupt() ISR(void) {
    // External INT Pin Interrupt (Fan Pulses)
    if (INTCONbits.IOCIF) {
        unsigned char port_a_ioc_flags = IOCAF;
        unsigned char port_b_ioc_flags = IOCBF;

        if (port_a_ioc_flags & (1 << 5)) { // Check if RA5 specifically triggered it
            fan_pulse_count++;
            IOCAFbits.IOCAF5 = 0; // Clear individual pin flag
        }
        // Handle encoder when ANY encoder pin (RA4, RA0, RA2, or RB5) has a pending flag.
        if ((port_a_ioc_flags & ((1 << 4) | (1 << 0) | (1 << 2))) != 0 ||
            (port_b_ioc_flags & (1 << 5)) != 0) {
            encoder_isr();
        }


        // IOCIF is shared by all IOC pins and must be cleared after their
        // individual flags have been handled.
        INTCONbits.IOCIF = 0;
    }
    
    // Timer1 Interrupt (100ms Timebase)
    if (PIR1bits.TMR1IF) {
        TMR1H = TMR1_PRELOAD_H;
        TMR1L = TMR1_PRELOAD_L;
        
        timer_100ms_ticks++;
        tach_flag = 1;       
        if (tach_elapsed_ticks < 0xFFFFU) {
            tach_elapsed_ticks++;
        }

        if (ebrake_screen_ticks_remaining > 0) {
            ebrake_screen_ticks_remaining--;
        }

        if (buzzer_active && ++buzzer_phase_ticks >= BUZZER_PHASE_TICKS) {
            buzzer_phase_ticks = 0;
            if (buzzer_on) {
                LATCbits.LATC2 = 0;
                buzzer_on = 0;
                buzzer_pulses_remaining--;
                if (buzzer_pulses_remaining == 0) {
                    buzzer_active = 0;
                }
            } else {
                LATCbits.LATC2 = 1;
                buzzer_on = 1;
            }
        }
        
        if (timer_100ms_ticks >= 10) { 
            timer_100ms_ticks = 0; 
            if (centrifuge_state == CENTRIFUGE_RUNNING && time_remaining_s > 0) {
                time_remaining_s--;
            }
        }
        PIR1bits.TMR1IF = 0;
    }

    // UART RX Interrupt Handler
    if (PIE1bits.RCIE && PIR1bits.RCIF) {
        // Handle framing error (FERR)
        if (RCSTAbits.FERR) {
            char dummy = RCREG; // Clear framing error
            RCSTAbits.SPEN = 0; 
            RCSTAbits.SPEN = 1; // Reset EUSART peripheral
            return;
        }
        // Handle overrun error (OERR)
        if (RCSTAbits.OERR) {
            RCSTAbits.CREN = 0; 
            RCSTAbits.CREN = 1; // Reset continuous receive logic
            rx_index = 0;
            command_ready = 0;
            return;
        }

        char received_byte = RCREG;
        
        // Combine recieved bytes into single buffer command
        if (!command_ready) {
            if (received_byte == '\n' || received_byte == '\r') {
                if (rx_index > 0) {
                    rx_buffer[rx_index] = '\0'; // Properly null terminate string
                    command_ready = 1;          // Flag background main loop
                }
            } else if (rx_index < (RX_BUFFER_SIZE - 1)) {
                rx_buffer[rx_index++] = received_byte;
            }
        }
    }
}

int main(){
    /*Clock and Pin Configuration*/
    clockAndpin_config();
    encoder_init();
    
    /*USART CONFIG*/
    usartConfig();
    setup_comms();

    i2c_Init();  // Initialize I2C communication
    pwm_init();
    timer1_init();

    initialize_OLED(OLED_RPM_CHANNEL, "--- RPM / PWM ---");
    initialize_OLED(OLED_TIMER_CHANNEL, "--- TIMER ---");

    display_Screens();

    INTCONbits.INTF = 0; // Clear the external interrupt flag
    INTCONbits.INTE = 0; // Disable the external interrupt (RA2)
    INTCONbits.IOCIE = 1; // Enable Interrupt-On-Change for RA5 (Fan Pulse Input)
    INTCONbits.PEIE = 1; // Enable peripheral interrupts (Required for Timer1)
    INTCONbits.GIE  = 1; // Enable global interrupts

    unsigned int final_count = 0;
    unsigned int startup_timer = 0;
    CentrifugeState previous_state = CENTRIFUGE_IDLE;

    while(1) {
        update_fan_power();
        update_safety_display();
#if MAGNET_SWITCH_TEST
        if (!ebrake_screen_active()) {
            display_Timer_Screen(0);
        }
#endif
        if (command_ready) {
            uart_command_handler();
        }

        if (encoder_update(ENC_RPM) != 0) {
            if (!ebrake_screen_active()) {
                i2c_MuxSelect(TCA9548A_ADDR, OLED_RPM_CHANNEL);
                display_Setting_Screen(OLED_ADDR, config_get_speed(), active_get_speed(), 0);
            }
            encoder_display_hold_ticks = ENCODER_DISPLAY_HOLD_TICKS;
        }

        if (encoder_update(ENC_TIME) != 0) {
            if (!ebrake_screen_active()) {
                i2c_MuxSelect(TCA9548A_ADDR, OLED_TIMER_CHANNEL);
                display_Setting_Screen(OLED_ADDR, config_get_duration(), active_get_duration(), 1);
#if MAGNET_SWITCH_TEST
                display_Timer_Screen(1);
#endif
            }
            encoder_display_hold_ticks = ENCODER_DISPLAY_HOLD_TICKS;
        }

        if (encoder_confirm_pressed()) {
            if (PORTBbits.RB7 != 0 && PORTCbits.RC1 == 0 &&
                encoder_display_hold_ticks == 0 &&
                centrifuge_state != CENTRIFUGE_RUNNING) {
                centrifuge_start();
            } else {
                encoder_display_hold_ticks = 0;
                centrifuge_stop();
            }
            display_Screens();
        }

        if (centrifuge_state == CENTRIFUGE_RUNNING &&
            previous_state != CENTRIFUGE_RUNNING) {
            reset_tach_measurement();
            time_remaining_s = active_get_duration();
            buzzer_stop();
        } else if (previous_state == CENTRIFUGE_RUNNING &&
                   centrifuge_state != CENTRIFUGE_RUNNING) {
            reset_tach_measurement();
            time_remaining_s = 0;
        }
        previous_state = centrifuge_state;
        // Convert the pulse count using the full elapsed sampling interval.
        if (tach_flag) {            
            INTCONbits.GIE = 0;
            final_count = fan_pulse_count;
            unsigned int elapsed_ticks = tach_elapsed_ticks;
            fan_pulse_count = 0;
            tach_elapsed_ticks = 0;
            tach_flag = 0;
            INTCONbits.GIE = 1;

            if (encoder_display_hold_ticks > 0) {
                encoder_display_hold_ticks--;
            }

            unsigned long measured_rpm = elapsed_ticks > 0
                ? ((unsigned long)final_count * TACH_RPM_PER_PULSE_PER_100MS) / elapsed_ticks
                : 0;
            unsigned int instant_rpm = measured_rpm > 65535UL
                ? 65535U
                : (unsigned int)measured_rpm;

            if (centrifuge_state == CENTRIFUGE_RUNNING) {
                if (instant_rpm <= 9000) {
                    if (rpm == 0 && instant_rpm > 0) {
                        rpm = instant_rpm;
                    } else {
                        rpm = (unsigned int)(((unsigned long)rpm * 85 + (unsigned long)instant_rpm * 15) / 100);
                    }
                smart_fan_control();
                }

                if (time_remaining_s == 0) {
                    centrifuge_state = CENTRIFUGE_COMPLETE;
                    buzzer_start_sequence(0);
                }
            } 
            else {
                // Standby / Staged Mode
                rpm = 0;
                startup_timer = 0; 
                set_fan_speed(0);
                
                extern unsigned long current_pwm_output;
                current_pwm_output = 0; 
            }

            if (encoder_display_hold_ticks == 0) {
                static unsigned char oled_divider = 0;
                oled_divider++;
                if (oled_divider >= 10) {
                    oled_divider = 0;
                    
                    unsigned int target_rpm = active_get_speed();
                    if (rpm >= (target_rpm - 50) && rpm <= (target_rpm + 50) && target_rpm > 0) {
                        LATA |= (1<<1);
                    } else {
                        LATA &= ~(1<<1);
                    }
                
                    unsigned long raw_pwm_copy = current_pwm_output;
                    unsigned int scaled_pwm_display = (unsigned int)(raw_pwm_copy / 3921L);
                    if (scaled_pwm_display > 255) scaled_pwm_display = 255;
                
                    printf("RPM:%u,PWM:%u,TRGT:%u,ENC:%u,STAGE:%d,TIME:%lu\r\n",
                            rpm, scaled_pwm_display, config_get_speed(), active_get_speed(),
                            (int)(centrifuge_state == CENTRIFUGE_RUNNING), time_remaining_s);
                
                    display_Screens();
                }
            }
        }

        update_fan_power();
    }
    return 0;
}
