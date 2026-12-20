#include "radio.h"

enum { TIMER4_CNT = 0x10804, COLCMD = 0x2801c, COLDATA = 0x28020 };

int m68_radio_upload(M61IO *io, unsigned key, unsigned value) {
    return m61_spi(io, key, value);
}

static int begin(M61IO *io) {
    if (!io || io->failed) return 0;
    io->failed = 1;
    return io->access != 0;
}

int m68_radio_time(M61IO *io, unsigned *ticks) {
    unsigned value = 0;
    if (!begin(io) || !ticks ||
        io->access(io->ctx, 0, TIMER4_CNT, &value) != 1) return 0;
    *ticks = value;
    io->failed = 0;
    return 1;
}

int m68_radio_channel(M61IO *io, unsigned channel) {
    if (!begin(io) || channel >= 40) return 0;
    unsigned data = 0x2000u + channel;
    unsigned command = (6u << 10) | 5u; /* link zero, fixed channel */
    /* Synchronous trace ordering only. No target csync or engine start. */
    if (io->access(io->ctx, 1, COLDATA, &data) != 1 ||
        io->access(io->ctx, 1, COLCMD, &command) != 1) return 0;
    io->failed = 0;
    return 1;
}

static int blocked(M61IO *io) {
    if (io) io->failed = 1;
    return 0;
}

int m68_radio_tx(M61IO *io, unsigned channel, unsigned deadline,
                 const unsigned char *pdu, unsigned len) {
    (void)channel;
    (void)deadline;
    (void)pdu;
    (void)len;
    return blocked(io);
}

int m68_radio_rx(M61IO *io, unsigned channel, unsigned deadline,
                 unsigned char *pdu, unsigned capacity, unsigned *len) {
    (void)channel;
    (void)deadline;
    (void)pdu;
    (void)capacity;
    (void)len;
    return blocked(io);
}
