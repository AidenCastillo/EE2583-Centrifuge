#ifndef QUADRATURE_H
#define QUADRATURE_H

// Hardware-independent decoder. Each knob owns one instance. The ISR owns
// previous/partial/count; the main loop owns last_count. Byte snapshots are
// atomic on the PIC. Consume at least once per 127 net detents.
typedef struct {
    unsigned char previous;
    volatile signed char partial;
    volatile unsigned char count;
    unsigned char last_count;
} QuadratureDecoder;

// Initialize before enabling interrupts. State is (CLK << 1) | DT.
static void quadrature_init(QuadratureDecoder *decoder, unsigned char state) {
    decoder->previous = state;
    decoder->partial = 0;
    decoder->count = 0;
    decoder->last_count = 0;
}

// ISR only. Positive sequence: 00 -> 10 -> 11 -> 01 -> 00.
// Opposite edges cancel bounce; invalid two-bit jumps discard partial clicks.
static void quadrature_sample(QuadratureDecoder *decoder, unsigned char current,
                              unsigned char edges_per_click) {
    unsigned char previous = decoder->previous;
    unsigned char changed = previous ^ current;
    if (changed == 3) {
        decoder->partial = 0;
    } else if (changed != 0) {
        // For a valid one-bit transition, old CLK equals new DT in the
        // positive sequence.
        if ((previous >> 1) == (current & 1)) decoder->partial++;
        else decoder->partial--;
    }
    decoder->previous = current;
    if (decoder->partial >= edges_per_click) {
        decoder->count++;
        decoder->partial = 0;
    } else if (decoder->partial <= -(int)edges_per_click) {
        decoder->count--;
        decoder->partial = 0;
    }
}

// Main loop only. Preserve the signed difference across the byte counter wrap.
static int quadrature_consume(QuadratureDecoder *decoder) {
    unsigned char count = decoder->count;
    int clicks = (int)count - (int)decoder->last_count;
    decoder->last_count = count;
    if (clicks > 127) clicks -= 256;
    else if (clicks < -128) clicks += 256;
    return clicks;
}

#endif
