
#include <xc.h>
#include "encoder.h"
#include "state.h"
#include "quadrature.h"

static QuadratureDecoder speed_decoder = {0};
static unsigned char encoder_button_latched = 0;
static unsigned char encoder_button_sample = 0;
static unsigned char encoder_button_stable = 0;
static unsigned char encoder_button_samples = 0;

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
static void time_encoder_init(void);

void encoder_init(void) {
    // Digital inputs
    ANSELA &= ~(1 << 4);
    ANSELB &= ~(1 << 5);
    ANSELC &= ~(1 << 0);
    TRISA  |=  (1 << 4); // CLK: RA4
    TRISB  |=  (1 << 5); // DT:  RB5
    TRISC  |=  (1 << 0); // SW: RC0 confirm button
    WPUCbits.WPUC0 = 1;   // Keep the active-low button released when open.
    OPTION_REGbits.nWPUEN = 0;

    quadrature_init(&speed_decoder, encoder_read());
    time_encoder_init();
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
void encoder_isr(void) {
    IOCAF &= ~(1 << 4);
    IOCBF &= ~(1 << 5);
    quadrature_sample(&speed_decoder, encoder_read(), ENCODER_EDGES_PER_CLICK);
}
// Call every main-loop pass, outside the once-per-second block.
// Returns the number of completed detents since the previous call.
uint8_t encoder_update(void) {
    int clicks = quadrature_consume(&speed_decoder);
    long next_target;

    // Leave the live target alone when there is no movement.
    if (clicks == 0) {
        return 0;
    }

    next_target = (long)config_get_speed()
                + (long)clicks * ENCODER_RPM_STEP
                              * ENCODER_DIRECTION;

    if (next_target < 0) {
        next_target = 0;
    } else if (next_target > ENCODER_MAX_RPM) {
        next_target = ENCODER_MAX_RPM;
    }

    config_set_speed((uint16_t)next_target);
    return (uint8_t)clicks;
}

// Returns one event for each press, even if the button remains held.
uint8_t encoder_confirm_pressed(void) {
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
}


static QuadratureDecoder time_decoder = {0};

static unsigned char time_encoder_read(void) {
    unsigned char pins = PORTA; // Sample both channels together.
    return (unsigned char)(((pins & 1) << 1) | ((pins >> 2) & 1));
}

// Call after clockAndpin_config(), before global interrupts are enabled.
static void time_encoder_init(void) {
    ANSELA &= (unsigned char)~TIME_ENCODER_PIN_MASK;
    TRISA |= TIME_ENCODER_PIN_MASK;
    WPUA |= TIME_ENCODER_PIN_MASK;
    OPTION_REGbits.nWPUEN = 0;
    quadrature_init(&time_decoder, time_encoder_read());
    IOCAFbits.IOCAF0 = 0;
    IOCAFbits.IOCAF2 = 0;
    IOCAP |= TIME_ENCODER_PIN_MASK;
    IOCAN |= TIME_ENCODER_PIN_MASK;
    INTCONbits.IOCIE = 1;
}

// Called only for RA0/RA2 IOC flags. Never updates duration, PWM or OLED here.
void time_encoder_isr(void) {
    unsigned char current;
    IOCAFbits.IOCAF0 = 0;
    IOCAFbits.IOCAF2 = 0;
    current = time_encoder_read();

    // Follow the pins while running, but discard movement rather than queue it.
    if (centrifuge_state == CENTRIFUGE_RUNNING) {
        time_decoder.previous = current;
        time_decoder.partial = 0;
        return;
    }
    quadrature_sample(&time_decoder, current, TIME_ENCODER_EDGES_PER_CLICK);
}

// Consume completed clicks each loop, including while running (no deferred edits).
// START snapshots the shared edit configuration into the active run.
unsigned char time_encoder_update(void) {
    int clicks = quadrature_consume(&time_decoder);
    long next;

    if (centrifuge_state == CENTRIFUGE_RUNNING) {
        unsigned char saved_gie = INTCONbits.GIE;
        INTCONbits.GIE = 0;
        time_decoder.partial = 0;
        INTCONbits.GIE = saved_gie;
        return 0;
    }
    if (clicks == 0) return 0;

    // Presets/UART may supply values outside this knob's range. Normalize only
    // on a physical edit; loading a preset alone retains existing behavior.
    if (config_get_duration() < TIME_ENCODER_MIN_S) next = TIME_ENCODER_MIN_S;
    else if (config_get_duration() > TIME_ENCODER_MAX_S) next = TIME_ENCODER_MAX_S;
    else next = (long)config_get_duration();
    next = TIME_ENCODER_MIN_S +
           ((next - TIME_ENCODER_MIN_S) / TIME_ENCODER_STEP_S) * TIME_ENCODER_STEP_S;
    next += (long)clicks * TIME_ENCODER_DIRECTION * TIME_ENCODER_STEP_S;
    while (next > TIME_ENCODER_MAX_S)
        next -= TIME_ENCODER_MAX_S - TIME_ENCODER_MIN_S + TIME_ENCODER_STEP_S;
    while (next < TIME_ENCODER_MIN_S)
        next += TIME_ENCODER_MAX_S - TIME_ENCODER_MIN_S + TIME_ENCODER_STEP_S;
    config_set_duration((uint16_t)next);
    return 1;
}
