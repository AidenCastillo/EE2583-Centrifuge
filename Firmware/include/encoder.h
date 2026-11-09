#ifndef ENCODER_H
#define ENCODER_H

#include <xc.h>

<<<<<<< HEAD
// The live controller target and pending encoder setting are defined in main.c.
extern unsigned int target_rpm;
extern unsigned int encoder_target_rpm;
extern volatile unsigned char timer_100ms_ticks;
=======
// This is the existing variable defined in main.c, not a second target.
extern unsigned int target_rpm;
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce

#define ENCODER_RPM_STEP        100
#define ENCODER_MAX_RPM         4500
#define ENCODER_DIRECTION       1  // Use -1 to reverse knob direction
#define ENCODER_EDGES_PER_CLICK 2  // Use 2 if two detents give one change
<<<<<<< HEAD
#define ENCODER_BUTTON_ACTIVE_LOW 1
=======
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce

// Only the ISR changes this counter.
static volatile unsigned char encoder_count = 0;
// Only the main loop changes this saved reading.
static unsigned char encoder_last_count = 0;
static unsigned char encoder_previous = 0;
static signed char encoder_partial = 0;
<<<<<<< HEAD
static unsigned char encoder_button_latched = 0;
static unsigned char encoder_button_sample = 0;
static unsigned char encoder_button_stable = 0;
static unsigned char encoder_button_samples = 0;
=======
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce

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
<<<<<<< HEAD
    TRISC  |=  (1 << 0); // SW: RC0 confirm button
    WPUCbits.WPUC0 = 1;   // Keep the active-low button released when open.
    OPTION_REGbits.nWPUEN = 0;
=======
    TRISC  |=  (1 << 0); // SW:  RC0 (no button action yet)
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce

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
   		 encoder_count++;
    	 encoder_partial = 0;
	} 

	else if (encoder_partial <= -ENCODER_EDGES_PER_CLICK) {
   		 encoder_count--;
   		 encoder_partial = 0;
	}
}
// Call every main-loop pass, outside the once-per-second block.
<<<<<<< HEAD
// Returns the number of completed detents since the previous call.
static int encoder_update(void) {
=======
static void encoder_update(void) {
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce
    unsigned char current_count;
    int clicks;
    long next_target;

    // Take one snapshot. Interrupts remain enabled.
    current_count = encoder_count;

    clicks = (int)current_count - (int)encoder_last_count;
    encoder_last_count = current_count;

    // Correct for the counter wrapping between 255 and 0.
    if (clicks > 127) {
        clicks -= 256;
    } else if (clicks < -128) {
        clicks += 256;
    }

<<<<<<< HEAD
    // Leave the live target alone when there is no movement.
    if (clicks == 0) {
        return 0;
    }

    next_target = (long)encoder_target_rpm
=======
    // Leave UART targets alone when there is no movement.
    if (clicks == 0) {
        return;
    }

    next_target = (long)target_rpm
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce
                + (long)clicks * ENCODER_RPM_STEP
                              * ENCODER_DIRECTION;

    if (next_target < 0) {
        next_target = 0;
    } else if (next_target > ENCODER_MAX_RPM) {
        next_target = ENCODER_MAX_RPM;
    }

<<<<<<< HEAD
    encoder_target_rpm = (unsigned int)next_target;
    return clicks;
}

// Returns one event for each press, even if the button remains held.
static unsigned char encoder_confirm_pressed(void) {
    unsigned char pressed;

    // Sample the button at the 100 ms timer cadence to reject encoder noise.
    if (timer_100ms_ticks == encoder_button_sample) {
        return 0;
    }
    encoder_button_sample = timer_100ms_ticks;

    pressed = (PORTC & (1 << 0)) == 0;

#if !ENCODER_BUTTON_ACTIVE_LOW
    pressed = !pressed;
#endif

    if (pressed == encoder_button_stable) {
        encoder_button_samples = 0;
    } else {
        encoder_button_samples++;
        if (encoder_button_samples >= 2) {
            encoder_button_stable = pressed;
            encoder_button_samples = 0;
            if (encoder_button_stable && !encoder_button_latched) {
                encoder_button_latched = 1;
                return 1;
            }
        }
    }

    if (!pressed) {
        encoder_button_latched = 0;
    }

    return 0;
=======
    target_rpm = (unsigned int)next_target;
>>>>>>> c2b2afd58ada6355de3b7dacadbd096c029e39ce
}

#endif
