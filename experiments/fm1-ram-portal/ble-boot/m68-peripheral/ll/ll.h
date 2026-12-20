#ifndef M68_LL_H
#define M68_LL_H
#include <stdint.h>

/* Offline peripheral. Times are wrapping microseconds, RX timestamps
 * refer to end of packet. PDU includes two header bytes, no AA or CRC. */
typedef struct {
    uint32_t at, aa, crc;
    uint8_t channel, len, pdu[39];
} ll_packet;

typedef struct {
    uint32_t next, deadline, interval, timeout, aa, crc, window;
    uint8_t adv[37], adv_len, channel, hop, map[37], used, unmapped;
    uint8_t connected, synced, sn, nesn, pending, tx_len, rx_len;
    uint8_t tx[27], rx[27];
} ll_state;

/* Static random address (wire order), up to 31 bytes of AD structures. */
int ll_init(ll_state *s, uint32_t now, const uint8_t address[6],
            const uint8_t *ad, unsigned len);
/* Call periodically even without RX. Returns 1 for a scheduled TX.
 * in may be null. Radio supplies CRC-checked packets on the selected PHY. */
int ll_step(ll_state *s, uint32_t now, const ll_packet *in, ll_packet *out);
/* Complete basic L2CAP frames including length and CID. One slot per
 * direction. Send returns 1 on enqueue. Receive returns length or 0. */
int ll_send(ll_state *s, const uint8_t *frame, unsigned len);
unsigned ll_recv(ll_state *s, uint8_t frame[27]);
void ll_disconnect(ll_state *s, uint32_t now);
#endif
