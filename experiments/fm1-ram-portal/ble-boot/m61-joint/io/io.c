#include "io.h"
_Static_assert(sizeof(unsigned) == 4, "32-bit words");

enum { CTL = 0x14028, DATA = 0x1402c, WAIT = 0x14034 };

static int put(M61IO *io, unsigned reg, unsigned value) {
    return io->access(io->ctx, 1, reg, &value) == 1;
}

static int idle(M61IO *io) {
    for (unsigned i = 0; i < 1000; ++i) {
        unsigned ctl;
        if (io->access(io->ctx, 0, CTL, &ctl) != 1) return 0;
        if (!(ctl & 0x700000)) return 1;
        if (!put(io, WAIT, 0)) return 0;
    }
    return 0;
}

int m61_spi(M61IO *io, unsigned key, unsigned value) {
    if (!io || io->failed) return 0;
    io->failed = 1;
    unsigned cmd = key & 255;
    if (!io->access || key > 65535 || (cmd != 14 && cmd != 13)) return 0;
    if (!idle(io) || !put(io, DATA, value) ||
        !put(io, CTL, 0x10000 | (key & 0xff00) | cmd)) return 0;
    for (unsigned i = 0; i < 10; ++i) {
        unsigned ctl;
        if (io->access(io->ctx, 0, CTL, &ctl) != 1 ||
            !put(io, CTL, i < 5 ? ctl | 16 : ctl & ~16u)) return 0;
    }
    if (!idle(io)) return 0;
    io->failed = 0;
    return 1;
}

/* Simultaneous RX then event. Charge every term against the earlier bound. */
int m61_poll(const M61Costs *us) {
    if (!us->guard || !us->rx || !us->event) return 0;
    unsigned left = us->response < us->reuse ? us->response : us->reuse;
    unsigned costs[] = {us->uncertainty, us->guard, us->detect, us->gap,
                        us->contention, us->rx, us->event, us->commit};
    for (unsigned i = 0; i < sizeof costs / sizeof *costs; ++i) {
        if (costs[i] >= left) return 0;
        left -= costs[i];
    }
    return 1;
}

/* One isolated full-capacity transfer, no release or restart. */
int m61_dma(M61DMA *d, enum M61Action action, unsigned decoded, unsigned size, unsigned write) {
    enum { NEW, ACTIVE, DONE, SEEN, STOPPED, WATCH, INVALID };
    static const unsigned offsets[] = {408, 692, 976, 1252};
    unsigned phase = d->phase;
    d->phase = INVALID;
    if (d->slot >= 4 || d->live_end < 0x3060 || d->base < d->live_end ||
        d->base > 0x8e1c || (d->base & 3)) return 0;
    unsigned capacity = d->slot < 2 ? 264 : 256;
    if (action == M61_BEAT) {
        if (phase != ACTIVE || write != (d->slot < 2) || !size ||
            d->covered >= capacity || size > capacity - d->covered ||
            decoded != d->base + offsets[d->slot] + d->covered) return 0;
        d->covered += size;
        d->phase = ACTIVE;
        return 1;
    }
    if (decoded || size || write) return 0;
    switch (action) {
    case M61_SUBMIT: if (phase != NEW || d->covered) return 0; break;
    case M61_COMPLETE: if (phase != ACTIVE || d->covered != capacity) return 0; break;
    case M61_VISIBLE: if (phase != DONE) return 0; break;
    case M61_STOP: if (phase != SEEN) return 0; break;
    case M61_IDLE: if (phase != STOPPED) return 0; break;
    default: return 0;
    }
    d->phase = phase + 1;
    return 1;
}
