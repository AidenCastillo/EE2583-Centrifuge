#ifndef ENCODER_H
#define ENCODER_H

#include <xc.h>

// This is the existing variable defined in main.c, not a second target.
extern unsigned int target_rpm;

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#define ENCODER_DIRECTION       -1  // Use -1 to reverse knob direction
#define ENCODER_EDGES_PER_CLICK 4  // Use 2 if two detents give one change

// The ISR collects clicks; the main loop collects and clears this total.
static volatile signed char encoder_pending = 0;
static unsigned char encoder_previous = 0;
static signed char encoder_partial = 0;

static unsigned char encoder_read(void) {
    unsigned char clk = (PORTA >> 4) & 1;
    unsigned char dt  = (PORTB >> 5) & 1;

    // State numbers: 0 = 00, 1 = 01, 2 = 10, 3 = 11.
    if (clk == 0 && dt == 0) {
        return 0;
    } else if (clk == 0 && dt == 1) {
        return 1;
    } else if (clk == 1 && dt == 0) {
        return 2;
    } else {
        return 3;
    }
}

// Call ONCE, after clockAndpin_config(), with global interrupts still off.
static void encoder_init(void) {
    // Digital inputs. Keep SW as an input because it is already wired.
    ANSELA &= ~(1 << 4);
    ANSELB &= ~(1 << 5);
    ANSELC &= ~(1 << 0);
    TRISA  |=  (1 << 4); // CLK: RA4
    TRISB  |=  (1 << 5); // DT:  RB5
    TRISC  |=  (1 << 0); // SW:  RC0 (no button action yet)

    encoder_previous = encoder_read();
    IOCAF &= ~(1 << 4);
    IOCBF &= ~(1 << 5);

    // Detect rising AND falling edges. Preserve the RA5 tach settings.
    IOCAP |= (1 << 4);
    IOCAN |= (1 << 4);
    IOCBP |= (1 << 5);
    IOCBN |= (1 << 5);
    INTCONbits.IOCIE = 1;
}

// Called by the existing ISR. No delays, printing, or PWM changes here.
static void encoder_isr(void) {
    unsigned char previous;
    unsigned char current;

    // A tach-only interrupt needs no encoder work.
    if ((IOCAF & (1 << 4)) == 0 && (IOCBF & (1 << 5)) == 0) {
        return;
    }

    // Clear only our flags, then sample the two signals.
    IOCAF &= ~(1 << 4);
    IOCBF &= ~(1 << 5);
    previous = encoder_previous;
    current = encoder_read();

    // One step in the positive direction: 00 -> 10 -> 11 -> 01 -> 00.
    if ((previous == 0 && current == 2) ||
        (previous == 2 && current == 3) ||
        (previous == 3 && current == 1) ||
        (previous == 1 && current == 0)) {

        encoder_partial++;
    }
    // One step in the negative direction: 00 -> 01 -> 11 -> 10 -> 00.
    else if ((previous == 0 && current == 1) ||
             (previous == 1 && current == 3) ||
             (previous == 3 && current == 2) ||
             (previous == 2 && current == 0)) {

        encoder_partial--;
    }
    else if (previous != current) {
        // It changed, but not in either valid sequence above.
        // Both bits changed, so discard this incomplete click.
        encoder_partial = 0;
    }
    // If previous == current, nothing moved and there is nothing to add.
    encoder_previous = current;

    // Opposite transitions cancel, helping reject ordinary contact bounce.
    if (encoder_partial >= ENCODER_EDGES_PER_CLICK) {
        if (encoder_pending < 100) {
            encoder_pending++;
        }
        encoder_partial = 0;
    } else if (encoder_partial <= -ENCODER_EDGES_PER_CLICK) {
        if (encoder_pending > -100) {
            encoder_pending--;
        }
        encoder_partial = 0;
    }
}

// Call in the main loop, outside the once-per-second block.
static void encoder_update(void) {

    if(encoder_pending == 0){
        return; 
    }
    unsigned char interrupts_enabled = INTCONbits.GIE;
    signed char clicks;
    long rpm_change;
    long next_target;

    // Briefly prevent an ISR from adding a click between copying and clearing.
    INTCONbits.GIE = 0;
    clicks = encoder_pending;
    encoder_pending = 0;
    INTCONbits.GIE = interrupts_enabled;

    // Leave UART targets alone when the knob is idle.
    if (clicks == 0) {
        return;
    }

    rpm_change = (long)clicks * ENCODER_RPM_STEP;
    rpm_change = rpm_change * ENCODER_DIRECTION;
    next_target = (long)target_rpm + rpm_change;

    if (next_target < 0) {
        next_target = 0;
    }
    if (next_target > ENCODER_MAX_RPM) {
        next_target = ENCODER_MAX_RPM;
    }

    target_rpm = (unsigned int)next_target;
}

#endif
