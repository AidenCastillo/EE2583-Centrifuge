#ifndef PWM_H
#define PWM_H

#include <xc.h>

//Global Variables 
#define PWM_freq 1000

extern unsigned int rpm;
extern unsigned int target_rpm;

#define KP 25
#define MAX_ADJUSTMENT 2

static unsigned int current_pwm_output = 0;

static void pwm_init(void) {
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


static void set_fan_speed(unsigned int duty_cycle) {
    if(duty_cycle > PWM_freq) duty_cycle = PWM_freq;
    
    CCPR2L = (duty_cycle >> 2);
    
    CCP2CON = (CCP2CON & 0xCF) | ((duty_cycle & 0x03) << 4);
}

void smart_fan_control(void) {
    int error = target_rpm - rpm;
    int adjustment = (KP * error) / 1000;

    if (adjustment > MAX_ADJUSTMENT)       adjustment = MAX_ADJUSTMENT;
    else if (adjustment < -MAX_ADJUSTMENT) adjustment = -MAX_ADJUSTMENT;

    int new_pwm = (int) current_pwm_output + adjustment;
    
    if (new_pwm < 0) new_pwm = 0;
    else if (new_pwm > 255) new_pwm = 255;
    
    current_pwm_output = (unsigned int)(new_pwm);

    // Need to multiply first to keep more precision
    unsigned int hardware_duty = (unsigned int)(((unsigned long)current_pwm_output * PWM_freq) / 255);

    set_fan_speed(hardware_duty);
}

#endif // PWM_H
