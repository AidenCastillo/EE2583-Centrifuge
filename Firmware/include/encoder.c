// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#include <xc.h>
#include "encoder.h"
#include "state.h"

// 16-byte lookup table stored in Flash (retlw).
// Index = (previous_state << 2) | current_state
static const int8_t enc_table[16] = {
     0, -1,  1,  0,
     1,  0,  0, -1,
    -1,  0,  0,  1,
     0,  1, -1,  0
};

static Encoder encoders[2] = {
    // [ENC_RPM]: CLK = RA4, DT = RB5
    { &PORTA, (1 << 4), &PORTB, (1 << 5), 0, 0, 0, 0 },
    // [ENC_TIME]: CLK = RA0, DT = RA2
    { &PORTA, (1 << 0), &PORTA, (1 << 2), 0, 0, 0, 0 }
};

static struct {
    unsigned latched : 1;
    unsigned stable  : 1;
    unsigned samples : 2;
} btn_state = {0, 0, 0};

static unsigned char encoder_button_sample = 0;

static inline uint8_t encoder_read(const Encoder *enc) {
    uint8_t state = 0;
    if (*(enc->clk_port) & enc->clk_mask) state |= 2;
    if (*(enc->dt_port)  & enc->dt_mask)  state |= 1;
    return state;
}

void encoder_init(void) {
    // Digital inputs. Keep SW as an input because it is already wired.
    ANSELA &= ~((1 << 4) | (1 << 0) | (1 << 2));
    ANSELB &= ~(1 << 5);
    ANSELC &= ~(1 << 0);

    // Set up pins for both encoders
    TRISA  |=  (1 << 4) | (1 << 0) | (1 << 2); // CLK: RA4 first encoder, RA0 second encoder, DT:  RA2 second encoder
    TRISB  |=  (1 << 5); // DT:  RB5 first encoder
    TRISC  |=  (1 << 0); // SW: RC0 confirm button, leave second disconnected
    
    WPUCbits.WPUC0 = 1;   // Keep the active-low button released when open.
    OPTION_REGbits.nWPUEN = 0;

    // encoders[ENC_RPM].previous  = encoder_read(&encoders[ENC_RPM]);
    // encoders[ENC_TIME].previous = encoder_read(&encoders[ENC_TIME]);
    encoders[ENC_RPM].previous = 0;
    encoders[ENC_TIME].previous = 0;

    IOCAF &= ~((1 << 4) | (1 << 0) | (1 << 2)); // Clear first encoder and second encoder flags
    IOCBF &= ~(1 << 5);

    // Detect rising AND falling edges. Preserve the RA5 tach settings.
    // TODO: move to specific pin configuration variables instead of masking.
    IOCAP |= (1 << 4) | (1 << 0);
    IOCAN |= (1 << 4) | (1 << 0);
    IOCAP |= (1 << 2);
    IOCAN |= (1 << 2);
    IOCBP |= (1 << 5);
    IOCBN |= (1 << 5);
    INTCONbits.IOCIE = 1;
}

static void encoder_process_isr(Encoder *enc) {
    uint8_t current = encoder_read(enc);
    uint8_t idx = (uint8_t)((enc->previous << 2) | current);
    int8_t step = enc_table[idx];

    enc->previous = current;

    if (step == 0) {
        if ((idx & 0x03) != (idx >> 2)) {
            enc->partial = 0;
        }
        return;
    }

    enc->partial += step;

    if (enc->partial >= ENCODER_EDGES_PER_CLICK) {
        enc->isr_count++;
        enc->partial = 0;
    } else if (enc->partial <= -ENCODER_EDGES_PER_CLICK) {
        enc->isr_count--;
        enc->partial = 0;
    }
}

void encoder_isr(void) {
    // Service Encoder 1 (RA4 / RB5) if either flag is set
    if (IOCAFbits.IOCAF4 || IOCBFbits.IOCBF5) {
        IOCAFbits.IOCAF4 = 0;
        IOCBFbits.IOCBF5 = 0;
        encoder_process_isr(&encoders[ENC_RPM]);
    }

    // Service Encoder 2 (RA0 / RA2) if either flag is set
    if (IOCAFbits.IOCAF0 || IOCAFbits.IOCAF2) {
        IOCAFbits.IOCAF0 = 0;
        IOCAFbits.IOCAF2 = 0;
        encoder_process_isr(&encoders[ENC_TIME]);
    }
}
// Use 16-bit instead of 32-bit for apply_steps():
static uint16_t apply_steps(uint16_t val, int8_t clicks, uint16_t step, uint16_t max_val) {
    while (clicks > 0) {
        val = (val <= (max_val - step)) ? (val + step) : max_val;
        clicks--;
    }
    while (clicks < 0) {
        val = (val >= step) ? (val - step) : 0;
        clicks++;
    }
    return val;
}


uint8_t encoder_update(EncoderID id) {
    Encoder *enc = &encoders[id];
    
    uint8_t current_count = enc->isr_count;
    int8_t clicks = (int8_t)(current_count - enc->last_count);
    enc->last_count = current_count;

    if (clicks == 0) {
        return 0;
    }

    int8_t dir_clicks = clicks * ENCODER_DIRECTION;

    if (id == ENC_RPM) {
        uint16_t rpm = (uint16_t)apply_steps(config_get_speed(), dir_clicks, ENCODER_RPM_STEP, ENCODER_MAX_RPM);
        config_set_speed(rpm);
    } else {
        // Replace with your actual duration config getter/setter functions
        uint16_t duration = apply_steps(config_get_duration(), dir_clicks, ENCODER_TIME_STEP, ENCODER_MAX_TIME);
        config_set_duration(duration);
    }

    return (uint8_t)(clicks < 0 ? -clicks : clicks);
}

uint8_t encoder_confirm_pressed(void) {
    if (timer_100ms_ticks == encoder_button_sample) {
        return 0;
    }
    encoder_button_sample = timer_100ms_ticks;

#if ENCODER_BUTTON_ACTIVE_LOW
    uint8_t pressed = !PORTCbits.RC0;
#else
    uint8_t pressed = PORTCbits.RC0;
#endif

    if (!pressed) {
        btn_state.latched = 0;
    }

    if (pressed == btn_state.stable) {
        btn_state.samples = 0;
        return 0;
    }

    if (++btn_state.samples >= 2) {
        btn_state.stable = pressed;
        btn_state.samples = 0;
        if (pressed && !btn_state.latched) {
            btn_state.latched = 1;
            return 1;
        }
    }

    return 0;
}

