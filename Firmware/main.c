#include <stdio.h>
#include <stdlib.h>
#include <xc.h>

#include "include/config.h"
#include "include/uart.h"
#include "include/i2c.h"
#include "include/i2c_OLED.h"
#include "include/pwm.h"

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
unsigned int fan_pulse_count = 0;

float rpm = 0.0f;
float target_rpm = 1000.0f;

volatile unsigned char timer_100ms_ticks = 0;
volatile unsigned char one_second_flag = 0;
unsigned long lastUpdateTime = 0;
const unsigned long updateInterval = 1000; // Update interval in milliseconds

void toggleLED(int ledPin) {
    LATC ^= (1 << ledPin);
}

void setLED(int ledPin, int state) {
    if (state) {
        LATC |= (1 << ledPin);
    } else {
        LATC &= ~(1 << ledPin);
    }
}

void timer1_init(void) {
    // T1CON: Clock source Fosc/4 (1MHz), 1:2 Prescaler (500kHz ticker), Timer1 ON
    T1CON = 0x11; 
    
    // Load preload values for 100ms interval
    TMR1H = TMR1_PRELOAD_H;
    TMR1L = 0xB0;
    
    // Clear Timer1 Flag and Enable Timer1 Interrupt
    PIR1bits.TMR1IF = 0;
    PIE1bits.TMR1IE = 1;
}

void __interrupt() ISR(void) {
    // External INT Pin Interrupt (Fan Pulses)
    if (INTCONbits.IOCIF) {
        if (IOCAFbits.IOCAF4) { // Check if RA4 specifically triggered it
            fan_pulse_count++;
            IOCAFbits.IOCAF4 = 0; // Clear individual pin flag
        }
        INTCONbits.IOCIF = 0; // Clear global IOC flag
    }
    
    // Timer1 Interrupt (100ms Timebase)
    if (PIR1bits.TMR1IF) {
        // Reload Timer1 immediately to maintain accurate timing
        TMR1H = TMR1_PRELOAD_H;
        TMR1L = 0xB0; // Directly applying the low byte literal
        
        timer_100ms_ticks++;
        if (timer_100ms_ticks >= 10) { // 100ms * 10 = 1 Second
            one_second_flag = 1;       // Signal the main loop
            timer_100ms_ticks = 0;     // Reset tick counter
        }
        
        PIR1bits.TMR1IF = 0; // Clear Timer1 interrupt flag
    }
}

int main(){
    /*Clock and Pin Configuration*/
    clockAndpin_config();      //Configures clock and pins, enables timers
    
    /*USART CONFIG*/
    usartConfig();
    setup_comms();

    i2c_Init();  // Initialize I2C communication
    pwm_init();
    timer1_init();

    I2C_OLED_Init(OLED_ADDR);
    OLED_Clear(OLED_ADDR);

    I2C_OLED_Pos(OLED_ADDR, 0, 0);
    OLED_PrintString(OLED_ADDR, "--- CENTRIFUGE ---");

    INTCONbits.INTF = 0; // Clear the external interrupt flag
    INTCONbits.INTE = 0; // Disbale the external interrupt (RA2)
    INTCONbits.IOCIE = 1; // Enable Interrupt-On-Change for RA4 (Fan Pulse Input)
    INTCONbits.PEIE = 1; // Enable peripheral interrupts (Required for Timer1)
    INTCONbits.GIE  = 1; // Enable global interrupts

    

    unsigned int final_count = 0;
    char buffer[20];
    target_rpm = 1000.0f;
    unsigned int startup_timer = 0;
    TMR0 = 0;
    
    while(1) {
        // Check if 1 second has elapsed
        if (one_second_flag) {
            
            INTCONbits.GIE = 0;
            final_count = fan_pulse_count;
            fan_pulse_count = 0; // Reset counter for the next second
            one_second_flag = 0; // Clear the flag
            INTCONbits.GIE = 1;

            float calculated_rpm = ((float)final_count * 30); 

            if (startup_timer < 5) {
                startup_timer++;
                set_fan_speed(1000); 
                extern float current_pwm_output; 
                current_pwm_output = 255.0f; 
                
                rpm = calculated_rpm; 
            } 
            else {
                // If the noise spikes to an impossible value (e.g., above 4500 RPM), 
                if (calculated_rpm > 4500.0f) {
                    // It's electrical noise
                } else {
                    // It's a realistic reading. Accept it.
                    rpm = calculated_rpm;
                }

                smart_fan_control(); 
            }

            display_RPM_Display(OLED_ADDR, target_rpm, rpm);
        }
    }
    return 0;
}
