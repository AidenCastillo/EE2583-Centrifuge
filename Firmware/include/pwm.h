#ifndef PWM_H
#define PWM_H

#include <xc.h>

// Global Variables
#define PWM_freq 1000

extern unsigned int rpm;
extern unsigned int target_rpm;

// To save memory, we scale most of the math to a 1000 scale then convert to the 1000 scale for the hardware PWM output.
// We can now use integer and long math to avoid floating point operations.
// Saved about 40% of total code size by using integer math.
#define KP_SCALED 25 
#define MAX_ADJUSTMENT 10000

static unsigned long current_pwm_output = 0;

static void pwm_init(void) {
    ANSELCbits.ANSC3 = 0; 
    TRISCbits.TRISC3 = 0; 

    // Max Duty Cycle is exactly 1000 counts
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

////static void set_fan_speed(unsigned int duty_cycle) {
   /// if(duty_cycle > PWM_freq) duty_cycle = PWM_freq;
    
  ///  CCPR2L = (duty_cycle >> 2);
 ///   CCP2CON = (CCP2CON & 0xCF) | ((duty_cycle & 0x03) << 4);
///}


static void set_fan_speed(unsigned int duty_cycle) {
    if(duty_cycle > PWM_freq) duty_cycle = PWM_freq;

    // Invert PWM to account for the transistor
    duty_cycle = PWM_freq - duty_cycle;

    CCPR2L = (duty_cycle >> 2);
    CCP2CON = (CCP2CON & 0xCF) | ((duty_cycle & 0x03) << 4);
}

void smart_fan_control(void) {
    if (PORTBbits.RB7 == 0) {
        // E-BRAKE is active, turn off the fan
        current_pwm_output = 0;
        set_fan_speed(0);
        return;
    }
    int error = (int)target_rpm - (int)rpm;
    long adjustment = (long)KP_SCALED * error;

    if (adjustment > MAX_ADJUSTMENT) {
        adjustment = MAX_ADJUSTMENT;
    } else if (adjustment < -MAX_ADJUSTMENT) {
        adjustment = -MAX_ADJUSTMENT;
    }

    long next_pwm = (long)current_pwm_output + adjustment;

    if (next_pwm < 0) {
        next_pwm = 0;
    } else if (next_pwm > 255000L) {
        next_pwm = 255000L;
    }
    
    current_pwm_output = (unsigned long)next_pwm;

    // convert to 1000 scale
    unsigned int hardware_duty = (unsigned int)((current_pwm_output * 2) / 510);

    set_fan_speed(hardware_duty);
}

#endif // PWM_H
