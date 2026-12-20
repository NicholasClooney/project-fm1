#ifndef M53_LINK_H
#define M53_LINK_H
// Protocol model. Time in 1.25 ms units from a monotonic synthetic clock.
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { MAX_IMAGE = 131072, MAX_PDU = 29 };
typedef struct {
    uint8_t *stage;
    uint32_t size, offset;
    uint64_t map, next, deadline;
    uint16_t interval, timeout;
    uint8_t hop, unmapped, channel, last;
    bool connected, aborted, event, busy, pending, sn, expected;
    uint8_t tx[MAX_PDU], tx_len;
    uint8_t rx[27], used, need;
} Link;

// Caller owns size bytes until disconnect. Old bytes are invalid on abort.
bool advertise(Link *, uint8_t *stage, uint32_t size);
bool scan(Link *);
bool connect_link(Link *, uint64_t anchor, uint16_t interval, uint16_t timeout,
                  uint64_t map, unsigned hop);
bool tick(Link *, uint64_t now);
bool receive(Link *, const uint8_t *pdu, size_t length, uint64_t now);
void tx_done(Link *);
void disconnect_link(Link *);
#endif
