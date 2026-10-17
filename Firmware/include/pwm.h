#ifndef PWM_H
#define PWM_H

#include <xc.h>

//Global Variables 
#define PWM_freq 1000

void pwm_init(void) {
    ANSELCbits.ANSC3 = 0; 
    TRISCbits.TRISC3 = 0; 

    // PWM Period
    PR2 = 249; 

    // Configure CCP2 module for PWM Mode
    CCP2CON = 0b00001100; // Single output; PWM Mode active-high
    
    // Timer2 on CCP2
    CCPTMRS0bits.C2TSEL = 0b00; 

    // Clear Timer2
    TMR2 = 0;
    // Turn Timer2 ON with Postscaler 1:1 and Prescaler 1:1
    T2CON = 0b00000100;
}


void set_fan_speed(unsigned int duty_cycle) {
    if(duty_cycle > PWM_freq) duty_cycle = PWM_freq;
    
    CCPR2L = (duty_cycle >> 2);
    
    CCP2CON = (CCP2CON & 0xCF) | ((duty_cycle & 0x03) << 4);
}

#endif
