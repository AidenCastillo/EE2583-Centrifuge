// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef PWM_H
#define PWM_H

#include <xc.h>
#include "state.h"

// Global Variables
#define PWM_freq 1000

extern unsigned int rpm;

// To save memory, we scale most of the math to a 1000 scale then convert to the 1000 scale for the hardware PWM output.
// We can now use integer and long math to avoid floating point operations.
// Saved about 40% of total code size by using integer math.
#define KP_SCALED 10 // Proportional gain (scaled)
#define KI_SCALED 0 // Integral gain (scaled)
#define KD_SCALED 2 // Derivative gain (scaled)
#define MAX_ADJUSTMENT_POS  8000L // Maximum positive adjustment (scaled)
#define MAX_ADJUSTMENT_NEG -12000L // Maximum negative adjustment (scaled)

static unsigned long current_pwm_output = 0;
static long integral_error = 0;
static long last_error = 0;

static void pwm_init(void) {
    LATCbits.LATC7 = 0;
    ANSELCbits.ANSC7 = 0;
    TRISCbits.TRISC7 = 0;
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


static void set_fan_speed(unsigned int duty_cycle) {
    if(duty_cycle > PWM_freq) duty_cycle = PWM_freq;

    #if FAN_PWM_INVERTED
    duty_cycle = PWM_freq - duty_cycle;
    #endif

    CCPR2L = (duty_cycle >> 2);
    CCP2CON = (CCP2CON & 0xCF) | ((duty_cycle & 0x03) << 4);
}

static void set_fan_power(unsigned char enabled) {
    LATCbits.LATC7 = enabled ? 1 : 0;
}

static void fan_emergency_stop(void) {
    set_fan_power(0);
    set_fan_speed(0);
    current_pwm_output = 0;
    integral_error = 0;
    last_error = 0;
}

void set_duration(unsigned long duration_s) {
    // Implementation for setting the duration of the centrifuge run
}

void smart_fan_control(void) {
    unsigned int target_rpm = active_get_speed();
    int error = (int)target_rpm - (int)rpm;
    
    long kp_active = KP_SCALED;
    long kd_multiplier = 15L; 
    
    // Check if we are running in the low-speed zone
    unsigned char is_low_speed = (target_rpm <= 600);
    
    if (is_low_speed) {
        kp_active = KP_SCALED / 4;   
        kd_multiplier = 5L;          
    }

    long p_term;
    long d_term;
    long i_term;
    long total_adjustment;
    
    if (error >= -50 && error <= 50) {
        if (is_low_speed) {
            // Low speed profile: freezes control adjustments to prevent oscillation
            p_term = 0;
            d_term = 0;
            integral_error = 0; 
            i_term = 0;
            total_adjustment = 0; 
        } else {
            // High speed profile: maintain active PID tracking
            p_term = (kp_active / 4) * error; 
            d_term = 0; // Drop derivative near target to avoid noise spikes
            
            integral_error += error;
            if (integral_error > 5000L) integral_error = 5000L;
            else if (integral_error < -5000L) integral_error = -5000L;
            i_term = (long)KI_SCALED * integral_error;
            
            total_adjustment = p_term + i_term + d_term;
        }
    } else {
        // Far from target: apply full PID control
        p_term = kp_active * error;
        
        integral_error += error; 
        long max_int = is_low_speed ? 2000L : 8000L;
        if (integral_error > max_int)  integral_error = max_int;
        if (integral_error < -max_int) integral_error = -max_int;
        i_term = (long)KI_SCALED * integral_error;

        long current_delta = error - last_error;
        d_term = kd_multiplier * current_delta; 
        long max_d = is_low_speed ? 3000L : 12000L;
        if (d_term > max_d)  d_term = max_d;
        if (d_term < -max_d) d_term = -max_d;
        
        total_adjustment = p_term + i_term + d_term;
    }
    
    last_error = error;

    long max_adj_pos = is_low_speed ? 2000L : MAX_ADJUSTMENT_POS;
    long max_adj_neg = is_low_speed ? -4000L : MAX_ADJUSTMENT_NEG;

    if (total_adjustment > max_adj_pos) total_adjustment = max_adj_pos;
    if (total_adjustment < max_adj_neg) total_adjustment = max_adj_neg;

    long next_pwm = (long)current_pwm_output + total_adjustment;

    if (next_pwm < 0) next_pwm = 0;
    else if (next_pwm > 1000000L) next_pwm = 1000000L;
    
    current_pwm_output = (unsigned long)next_pwm;

    // convert to 1000 scale
    unsigned int hardware_duty = (unsigned int)((current_pwm_output * 2) / 1000);

    set_fan_speed(hardware_duty);
}

#endif // PWM_H
