#include "link.h"
#include "runtime.h"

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
bool advertise(Link *l, uint8_t *stage, uint32_t size) {
    static const uint8_t adv[] = {ADDRESS, 2,1,6};
    if (!stage || size < 16 || size > MAX_IMAGE) return abort_link(l);
    *l = (Link){.stage = stage, .size = size};
    send_pdu(l, 0x40, adv, sizeof adv);
    return true;
}

bool scan(Link *l) {
    static const uint8_t response[] = {ADDRESS, 4,9,'M','5','3'};
    if (!l->stage || l->connected || l->busy) return false;
    send_pdu(l, 0x44, response, sizeof response);
    return true;
}

void tx_done(Link *l) {
    l->busy = false; // Only peer NESN releases the outstanding LL payload.
}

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

// Synthetic primary service, write-only declaration and value, handles 1..3.
#define UUID(x) x,0,0,0,0,0,0,0x80,0,0x40,0,0,0x53,0x4d,0,0
static const uint8_t service[] = {UUID(1)}, value[] = {UUID(2)};

static unsigned att(Link *l, const uint8_t *p, unsigned n, uint8_t *out) {
    unsigned op = p[0], h = n >= 3 ? le16(p+1) : 0;
    unsigned error = 4; // Invalid PDU
    if (op & 0x40) return 0; // Ignore commands without a response.
    if (op == 2 && n == 3 && h >= 23) {
        memcpy(out, (uint8_t[]){3,23,0}, 3);
        return 3;
    }
    if (op == 2) h = 0;
    if (op == 0x12 && n >= 3) {
        if (!h || h > 3) error = 1;
        else if (h != 3) error = 3;
        else if (n < 8) error = 13;
        else if (!stage_chunk(l, p+3, n-3)) error = 0x80;
        else {
            out[0] = 0x13;
            return 1;
        }
    } else if ((op == 4 && n == 5) || ((op == 8 || op == 16) && n == 7)) {
        unsigned end = le16(p+3);
        error = 10;
        if (!h || end < h) error = 1;
        else if (op == 16 && le16(p+5) != 0x2800) error = 16;
        else if (op == 16 && h == 1) {
            memcpy(out, (uint8_t[]){17,20,1,0,3,0,UUID(1)}, 22);
            return 22;
        } else if (op == 8 && le16(p+5) == 0x2803 && h <= 2 && end >= 2) {
            memcpy(out, (uint8_t[]){9,21,2,0,8,3,0,UUID(2)}, 23);
            return 23;
        } else if (op == 4 && h <= 2) {
            memcpy(out, (uint8_t[]){5,1}, 2);
            unsigned i = 2;
            for (; h <= 2 && h <= end; ++h, i += 4)
                memcpy(out+i, (uint8_t[]){h,0,h == 1 ? 0 : 3,0x28}, 4);
            return i;
        } else if (op == 4 && h == 3) {
            memcpy(out, (uint8_t[]){5,2,3,0,UUID(2)}, 20);
            return 20;
        }
    } else if (op == 10 && n == 3) {
        if (h == 1 || h == 2) {
            out[0] = 11;
            if (h == 2) memcpy(out+1, (uint8_t[]){8,3,0}, 3);
            memcpy(out+(h == 1 ? 1 : 4), h == 1 ? service : value, 16);
            return h == 1 ? 17 : 20;
        }
        error = h == 3 ? 2 : 1;
    } else if (op != 2 && op != 4 && op != 8 && op != 16 && op != 0x12)
        error = 6;
    memcpy(out, (uint8_t[]){1,op,h,h >> 8,error}, 5);
    return 5;
}

static unsigned dispatch(Link *l, uint8_t *out) {
    unsigned cid = le16(l->rx+2), n = l->need - 4;
    uint8_t *p = l->rx+4;
    if (cid == 4) n = att(l,p,n,out+4);
    else if (cid == 5 && n >= 4 && p[1] && le16(p+2) == n-4 && p[0] != 1) {
        memcpy(out+4, (uint8_t[]){1,p[1],2,0,0,0}, 6);
        n = 6;
    } else if (cid == 6 && p[0] != 5) {
        memcpy(out+4, (uint8_t[]){5,5}, 2); // Pairing not supported
        n = 2;
    } else return 0;
    memcpy(out, (uint8_t[]){n,0,cid,0}, 4);
    return n ? n+4 : 0;
}

bool receive(Link *l, const uint8_t *p, size_t length, uint64_t now) {
    if (!l->connected || l->busy || !l->event) return false;
    if (now >= l->deadline || now >= l->next || now < l->next - l->interval ||
        now > UINT64_MAX - l->timeout || !p || length < 2 || length > MAX_PDU ||
        p[1] != length-2 || !(p[0]&3) || (p[0]&0xe0)) return abort_link(l);
    l->event = false;
    l->deadline = now + l->timeout;
    unsigned id = p[0]&3, n = p[1];
    bool fresh = ((p[0]>>3)&1) == l->expected;
    if (l->pending && ((p[0]>>2)&1) != l->sn) {
        l->pending = false;
        l->sn = !l->sn;
    }
    if (fresh && id == 3 && n && p[2] == 2) return abort_link(l);
    if (l->pending) {
        // Backpressure. Keep NESN unchanged until peer accepts our reply.
        l->busy = true;
        return true;
    }
    uint8_t out[27] = {0};
    unsigned len = 0, type = 1;
    p += 2;
    if (fresh) {
        l->expected = !l->expected;
        if (id == 3) {
            if (!n) return abort_link(l);
            type = 3;
            if (p[0] == 8 && n == 9) {
                out[0] = 9; // Feature response, no optional features
                len = 9;
            } else if (p[0] != 7) {
                out[0] = 7;
                out[1] = p[0];
                len = 2;
            } else type = 1;
        } else if (id == 2 || n) {
            if (id == 2) {
                if (l->used || n < 4 || !le16(p) || le16(p) > 23)
                    return abort_link(l);
                l->need = 4 + le16(p);
            }
            if (!l->need || n > (unsigned)(l->need - l->used)) return abort_link(l);
            memcpy(l->rx + l->used,p,n);
            l->used += n;
            if (l->used == l->need) {
                len = dispatch(l,out);
                l->used = l->need = 0;
                if (len) type = 2;
            }
        }
    }
    send_pdu(l, type | (l->expected << 2) | (l->sn << 3), out, len);
    return true;
}
