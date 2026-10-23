#ifndef PWM_H
#define PWM_H

#include <xc.h>

//Global Variables 
#define PWM_freq 1000

float rpm;
float target_rpm;

#define KP 0.025f
#define MAX_ADJUSTMENT 2.0f

static float current_pwn_output = 0.0f;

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

void smart_fan_control(float target_rpm, float rpm) {
    float error = target_rpm - rpm;
    float adjustment = KP * error;

    if (adjustment > MAX_ADJUSTMENT) {
        adjustment = MAX_ADJUSTMENT;
    } else if (adjustment < -MAX_ADJUSTMENT) {
        adjustment = -MAX_ADJUSTMENT;
    }

    current_pwn_output += adjustment;

    if (current_pwn_output < 0) {
        current_pwn_output = 0;
    } else if (current_pwn_output > 255.0f) {
        current_pwn_output = 255.0f;
    }

    unsigned int hardware_duty = (unsigned int) (current_pwn_output * (PWM_freq / 255.0f));
    set_fan_speed(hardware_duty);
}

#endif // PWM_H
