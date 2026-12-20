#include "../../m53-boot/protocol/link.h"
#ifdef HOST
#include <string.h>
#else
#include "../../m53-boot/protocol/runtime.h"
#endif

static unsigned le16(const uint8_t *p) {
    return p[0] | (p[1] << 8);
}

void disconnect_link(Link *l) {
    *l = (Link){.aborted = true};
}

static bool abort_link(Link *l) {
    disconnect_link(l);
    return false;
}

static void send_pdu(Link *l, unsigned header, const uint8_t *data, unsigned n) {
    l->tx[0] = header;
    l->tx[1] = n;
    memcpy(l->tx + 2, data, n);
    l->tx_len = n + 2;
    l->busy = true;
    l->pending = l->connected;
}

#define ADDRESS 1,2,3,4,5,0xc0
#ifdef M78_NAME
// RAM test only: a complete local name, so a Mac can find the device by name.
#define AD 2,1,6, 8,9,'F','M','1','-','M','7','8'  /* must equal DEVICE_NAME in host/send.py */
#else
#define AD 2,1,6
#endif
bool advertise(Link *l, uint8_t *stage, uint32_t size) {
    static const uint8_t adv[] = {ADDRESS, AD};
    if (!stage || size < 16 || size > MAX_IMAGE) return abort_link(l);
    *l = (Link){.stage = stage, .size = size};
    send_pdu(l, 0x40, adv, sizeof adv);
    return true;
}

#if 0
bool scan(Link *l) {
    static const uint8_t response[] = {ADDRESS, 4,9,'M','5','3'};
    if (!l->stage || l->connected || l->busy) return false;
    send_pdu(l, 0x44, response, sizeof response);
    return true;
}

#endif
void tx_done(Link *l) {
    l->busy = false; // Only peer NESN releases the outstanding LL payload.
}

#if 0
static unsigned count_channels(uint64_t map) {
    unsigned n = 0;
    for (; map; map &= map - 1) ++n;
    return n;
}

bool connect_link(Link *l, uint64_t anchor, uint16_t interval, uint16_t timeout,
                  uint64_t map, unsigned hop) {
    if (!l->stage || l->busy || l->connected || hop < 5 || hop > 16 ||
        map >> 37 || count_channels(map) < 2 || interval < 6 || interval > 3200 ||
        timeout < 80 || timeout > 25600 || timeout % 8 || timeout <= 2 * interval ||
        anchor > UINT64_MAX - timeout) return false;
    l->connected = true;
    l->map = map;
    l->hop = hop;
    l->interval = interval;
    l->timeout = timeout;
    l->next = anchor;
    l->deadline = anchor + timeout;
    return true;
}

bool tick(Link *l, uint64_t now) {
    if (!l->connected) return false;
    if (now >= l->deadline) return abort_link(l);
    if (now < l->next) return false;
    // CSA #1 including missed events. One central packet per event.
    uint64_t steps = (now - l->next) / l->interval + 1;
    l->unmapped = (l->unmapped + steps * l->hop) % 37;
    l->channel = l->unmapped;
    if (!(l->map & (1ULL << l->channel))) {
        unsigned rank = l->unmapped % count_channels(l->map);
        for (unsigned i = 0; i < 37; ++i)
            if ((l->map >> i & 1) && rank-- == 0) {
                l->channel = i;
                break;
            }
    }
    if (UINT64_MAX - l->next < steps * l->interval) return abort_link(l);
    l->next += steps * l->interval;
    l->event = !l->busy;
    return l->event;
}

#endif
static bool stage_chunk(Link *l, const uint8_t *p, unsigned n) {
    if (n < 5 || n > 20) return false;
    uint32_t at = le16(p) | ((uint32_t)le16(p + 2) << 16);
    n -= 4;
    p += 4;
    if (at > l->size || n > l->size - at) return false;
    if (at != l->offset)
        return n == l->last && at == l->offset - n &&
               memcmp(l->stage + at, p, n) == 0;
    memcpy(l->stage + at, p, n);
    l->offset += n;
    l->last = n;
    return true;
}

#ifdef M78_DISCOVERY
// RAM test only (size check leaves it out): the least GATT a Mac needs before it will write handle 3.
// Handle 1 service 0xFFF0, 2 characteristic declaration, 3 value 0xFFF1 (write request).
static unsigned discover(const uint8_t *p, unsigned n, uint8_t *out) {
    unsigned op = p[0], s = n >= 3 ? le16(p+1) : 0;
    if (n == 7 && op == 0x10 && le16(p+5) == 0x2800 && s <= 1) {
        memcpy(out, (uint8_t[]){0x11,6,1,0,3,0,0xf0,0xff}, 8); return 8;
    }
    if (n == 7 && op == 0x08 && le16(p+5) == 0x2803 && s <= 2 && le16(p+3) >= 2) {
        memcpy(out, (uint8_t[]){9,7,2,0,8,3,0,0xf1,0xff}, 9); return 9;
    }
    memcpy(out, (uint8_t[]){1,op,s,s >> 8,0x0a}, 5);
    return 5;
}
#endif
static unsigned att(Link *l, const uint8_t *p, unsigned n, uint8_t *out) {
    unsigned op = p[0], h = n >= 3 ? le16(p+1) : 0;
    if (op & 0x40) return 0;
#ifdef M78_DISCOVERY
    if (op == 0x10 || op == 0x08 || op == 4) return discover(p, n, out);
#endif
    if (op == 2 && n == 3) { memcpy(out, (uint8_t[]){3,23,0}, 3); return 3; }
    if (op == 0x12 && n >= 8 && h == 3 && stage_chunk(l, p+3, n-3)) { out[0] = 0x13; return 1; }
    memcpy(out, (uint8_t[]){1,op,h,h >> 8,6}, 5);
    return 5;
}
static unsigned dispatch(Link *l, uint8_t *out) {
    unsigned n = l->need - 4;
    if (le16(l->rx+2) != 4) return 0;
    n = att(l, l->rx+4, n, out+4);
    memcpy(out, (uint8_t[]){n,0,4,0}, 4);
    return n ? n+4 : 0;
}
#include "../../m73-fused/link.h"
unsigned m73_dispatch(Link *l, unsigned length, uint8_t out[27]) {
 l->need = length; unsigned n = dispatch(l, out); l->need = 0; return n;
}
