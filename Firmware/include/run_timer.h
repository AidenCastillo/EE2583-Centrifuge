#ifndef RUN_TIMER_H
#define RUN_TIMER_H

// Use the existing 100 ms Timer1 interrupt. Separate fractional-second state
// keeps button debounce/tach cadence independent of when a run reaches speed.
#define RUN_TIMER_RPM_TOLERANCE 50U
extern volatile unsigned char is_running;
extern volatile unsigned long time_remaining_s;
static volatile unsigned char run_timer_armed = 0;
static volatile unsigned char run_timer_ticks = 0;

// Both local and UART START reset the timing phase, including repeated START.
static void run_timer_start(unsigned long duration_s) {
    unsigned char saved_gie = INTCONbits.GIE;
    INTCONbits.GIE = 0;
    run_timer_armed = 0;
    run_timer_ticks = 0;
    time_remaining_s = duration_s;
    is_running = 1; // Motor control runs during spin-up; countdown does not.
    INTCONbits.GIE = saved_gie;
}

// Main loop, after updating measured RPM from a valid tach sample. Latch the
// first arrival at speed; later speed changes/dips do not pause the countdown.
static void run_timer_check_speed(unsigned int target, unsigned int measured) {
    unsigned int difference;
    if (!is_running || run_timer_armed || target == 0 || measured == 0) return;
    difference = measured > target ? measured - target : target - measured;
    if (difference <= RUN_TIMER_RPM_TOLERANCE) {
        unsigned char saved_gie = INTCONbits.GIE;
        INTCONbits.GIE = 0;
        run_timer_ticks = 0;
        run_timer_armed = 1;
        INTCONbits.GIE = saved_gie;
    }
}

// ISR only. Ten subsequent 100 ms ticks make one countdown second.
static void run_timer_tick_100ms(void) {
    if (!is_running || !run_timer_armed) return;
    if (++run_timer_ticks >= 10) {
        run_timer_ticks = 0;
        if (time_remaining_s > 0) time_remaining_s--;
    }
}

#endif
