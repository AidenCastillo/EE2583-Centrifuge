#include <xc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "include/config.h"
#include "include/i2c.h"
#include "include/i2c_OLED.h"
#include "include/pwm.h"
#include "include/uart.h"
#include "include/encoder.h"
#include "include/time_encoder.h"
#include "include/time_encoder_display.h"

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

// Timer1 preload value for 100ms interval @ 4MHz (with 1:2 Prescaler)
// 65536 - (100ms / (4 / 4MHz * 2)) = 65536 - 50000 = 15536 -> 0x3CB0
#define TMR1_PRELOAD_H 0x3C
#define TMR1_PRELOAD_L 0xB0

// Fan pulse counter
volatile unsigned int fan_pulse_count = 0;
unsigned int rpm = 0;
unsigned int target_rpm = 0;
unsigned int encoder_target_rpm = 0;
unsigned int profile_target = 0;
#define ENCODER_DISPLAY_HOLD_TICKS 30
unsigned char encoder_display_hold_ticks = 0;

volatile unsigned char timer_100ms_ticks = 0;
volatile unsigned char tach_flag = 0; 

// Streamlined Control Flags
volatile unsigned char is_running = 0; // 0 = IDLE, 1 = RUNNING
unsigned long active_duration_s = 60;
volatile unsigned long time_remaining_s = 0;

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
      // Handle encoder only when an encoder pin has a pending flag.
      if ((port_a_ioc_flags & (1 << 4)) != 0 ||
          (port_b_ioc_flags & (1 << 5)) != 0) {
          encoder_isr();
      }
      if (port_a_ioc_flags & TIME_ENCODER_PIN_MASK) {
          time_encoder_isr();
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
        
        if (timer_100ms_ticks >= 10) { 
            timer_100ms_ticks = 0; 
        }
        run_timer_tick_100ms();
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
    time_encoder_init();
    
    /*USART CONFIG*/
    usartConfig();
    setup_comms();

    i2c_Init();  // Initialize I2C communication
    pwm_init();
    timer1_init();

    I2C_OLED_Init(OLED_ADDR);
    OLED_Clear(OLED_ADDR);

#if !OLED_COMPACT_UI
    I2C_OLED_Pos(OLED_ADDR, 0, 0);
    OLED_PrintString(OLED_ADDR, "--- CENTRIFUGE ---");
#endif

    INTCONbits.INTF = 0; // Clear the external interrupt flag
    INTCONbits.INTE = 0; // Disable the external interrupt (RA2)
    INTCONbits.IOCIE = 1; // Enable Interrupt-On-Change for RA5 (Fan Pulse Input)
    INTCONbits.PEIE = 1; // Enable peripheral interrupts (Required for Timer1)
    INTCONbits.GIE  = 1; // Enable global interrupts

    

    unsigned int final_count = 0;
    unsigned int startup_timer = 0;

    while(1) {
    
        if (command_ready) {
            uart_command_handler();
        }

        time_encoder_update();
        time_encoder_display(OLED_ADDR, active_duration_s);

        if (encoder_update() != 0) {
            display_Encoder_Setting(OLED_ADDR, encoder_target_rpm, target_rpm);
            encoder_display_hold_ticks = ENCODER_DISPLAY_HOLD_TICKS;
        }

        if (encoder_confirm_pressed()) {
            target_rpm = encoder_target_rpm;
            if (encoder_display_hold_ticks == 0 && !is_running) {
                profile_target = encoder_target_rpm;
                if (active_duration_s == 0) {
                    active_duration_s = 60;
                }
                run_timer_start(active_duration_s);
            } else {
                encoder_display_hold_ticks = 0;
            }
            display_RPM_Display(OLED_ADDR, target_rpm, rpm);
        }
        // Check if 1 second has elapsed
        if (tach_flag) {            
            INTCONbits.GIE = 0;
            final_count = fan_pulse_count;
            fan_pulse_count = 0; // Reset counter for the next second
            tach_flag = 0; // Clear the flag
            INTCONbits.GIE = 1;

            if (encoder_display_hold_ticks > 0) {
                encoder_display_hold_ticks--;
            }

            unsigned int instant_rpm = ((unsigned int)final_count * 300);

            if (is_running) {
                if (instant_rpm <= 9000) {
                    if (rpm == 0 && instant_rpm > 0) {
                        rpm = instant_rpm;
                    } else {
                        rpm = (unsigned int)(((unsigned long)rpm * 85 + (unsigned long)instant_rpm * 15) / 100);
                    }
                smart_fan_control();
                run_timer_check_speed(target_rpm, rpm);
                }

                if (time_remaining_s == 0) {
                    is_running = 0;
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
                    
                    if (rpm >= (target_rpm - 50) && rpm <= (target_rpm + 50) && target_rpm > 0) {
                        LATA |= (1<<1);
                    } else {
                        LATA &= ~(1<<1);
                    }
                
                    unsigned long raw_pwm_copy = current_pwm_output;
                    unsigned int scaled_pwm_display = (unsigned int)(raw_pwm_copy / 3921L);
                    if (scaled_pwm_display > 255) scaled_pwm_display = 255;
                
                    printf("RPM:%u,PWM:%u,TRGT:%u,ENC:%u,STAGE:%d,TIME:%lu\r\n",
                            rpm, scaled_pwm_display, target_rpm, encoder_target_rpm,
                            (int)is_running, time_remaining_s);
                
                    display_RPM_Display(OLED_ADDR, target_rpm, rpm);
                }
            }
        }
    }
    return 0;
}
