#ifndef M68_RADIO_H
#define M68_RADIO_H
#include "../../m61-joint/io/io.h"

/* Offline register trace only. Supply a bounded synchronous mock.
 * Return 1 on trace success, 0 on failure. Discard failed epochs. */
int m68_radio_upload(M61IO *io, unsigned key, unsigned value);
int m68_radio_time(M61IO *io, unsigned *ticks);
int m68_radio_channel(M61IO *io, unsigned channel);

/* Physical packet operations remain blocked (return 0, no accesses).
 * BLE channel 0..39, absolute tick deadline, lengths in bytes. */
int m68_radio_tx(M61IO *io, unsigned channel, unsigned deadline,
                 const unsigned char *pdu, unsigned len);
int m68_radio_rx(M61IO *io, unsigned channel, unsigned deadline,
                 unsigned char *pdu, unsigned capacity, unsigned *len);
#endif
