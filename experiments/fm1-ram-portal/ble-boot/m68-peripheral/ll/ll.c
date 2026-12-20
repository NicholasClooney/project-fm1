#include "ll.h"

#define ADV_AA 0x8e89bed6u
#define ADV_CRC 0x555555u

static void copy(uint8_t *dst, const uint8_t *src, unsigned n) {
    while (n--) *dst++ = *src++;
}

static uint32_t le(const uint8_t *p, unsigned n) {
    uint32_t v = 0;
    while (n) v = (v << 8) | p[--n];
    return v;
}

void ll_disconnect(ll_state *s, uint32_t now) {
    s->connected = s->synced = s->pending = s->tx_len = s->rx_len = 0;
    s->sn = s->nesn = s->unmapped = 0;
    s->channel = 39;
    s->next = now;
    s->window = now;  /* No request window until an advertisement. */
    s->aa = ADV_AA;
    s->crc = ADV_CRC;
}

int ll_init(ll_state *s, uint32_t now, const uint8_t address[6],
            const uint8_t *ad, unsigned len) {
    if (len > 31 || address[5] < 192 || (len && !ad)) return 0;
    copy(s->adv, address, 6);
    copy(s->adv + 6, ad, len);
    s->adv_len = 6 + len;
    ll_disconnect(s, now);
    return 1;
}

static void hop(ll_state *s) {
    unsigned c = (s->unmapped + s->hop) % 37;
    s->unmapped = c;
    s->channel = s->map[c % s->used];
    for (unsigned i = 0; i < s->used; i++)
        if (s->map[i] == c) s->channel = c;
}

static void establish(ll_state *s, const ll_packet *in) {
    const uint8_t *p = in->pdu + 14;
    if (in->len != 36 || in->pdu[1] != 34 || (in->pdu[0] & 0xbf) != 0x85)
        return;
    for (unsigned i = 0; i < 6; i++)
        if (in->pdu[8+i] != s->adv[i]) return;
    unsigned win = p[7], off = le(p+8, 2), iv = le(p+10, 2);
    unsigned latency = le(p+12, 2), timeout = le(p+14, 2), h = p[21] & 31;
    uint32_t aa = le(p, 4);
    if (!win || win > 8 || win >= iv || off > iv || iv < 6 || iv > 3200 ||
        latency > 499 || timeout < 10 || timeout > 3200 ||
        timeout * 4 <= (latency + 1) * iv || h < 5 || h > 16 ||
        (p[20] & 224) || aa == ADV_AA || !aa || aa == 0xffffffffu) return;
    s->used = 0;
    for (unsigned i = 0; i < 37; i++)
        if (p[16+i/8] & (1u << (i%8))) s->map[s->used++] = i;
    if (s->used < 2) return;
    s->aa = aa;
    s->crc = le(p+4, 3);
    s->hop = h;
    s->connected = 1;
    s->interval = 1250 * iv;
    s->timeout = 10000 * timeout;
    s->window = 1250 * win;
    s->next = in->at + 1250 * (1 + off);
    s->deadline = s->next + 6 * s->interval;
    hop(s);
}

static int valid(const uint8_t *p, unsigned n) {
    return n >= 4 && n <= 27 && le(p, 2) == n - 4 && le(p+2, 2);
}

int ll_send(ll_state *s, const uint8_t *frame, unsigned len) {
    if (!s->connected || s->tx_len || !valid(frame, len)) return 0;
    copy(s->tx, frame, len);
    s->tx_len = len;
    return 1;
}

unsigned ll_recv(ll_state *s, uint8_t frame[27]) {
    unsigned n = s->rx_len;
    copy(frame, s->rx, n);
    s->rx_len = 0;
    return n;
}

static void advance(ll_state *s) {
    s->next += s->interval;
    hop(s);
}

int ll_step(ll_state *s, uint32_t now, const ll_packet *in, ll_packet *out) {
    if (in && (in->at != now || in->aa != s->aa || in->crc != s->crc)) in = 0;
    if (!s->connected) {
        if (in && in->channel == s->channel && now == s->window &&
            (int32_t)(now - s->next) < 0)
            establish(s, in);
        if (s->connected || (int32_t)(now - s->next) < 0) return 0;
        s->channel = s->channel == 39 ? 37 : s->channel + 1;
        s->next = now + (s->channel == 39 ? 16000 : 2000);
        s->window = now + 80 + 8*s->adv_len + 150 + 352;
        out->at = now;
        out->channel = s->channel;
        out->pdu[0] = 0x40;
        out->pdu[1] = s->adv_len;
        copy(out->pdu+2, s->adv, s->adv_len);
    } else {
        if ((int32_t)(now - s->deadline) >= 0) {
            ll_disconnect(s, now);
            return 0;
        }
        /* Allow the longest packet to finish before abandoning a window. */
        while ((int32_t)(now - s->next) > (int32_t)s->window + 296)
            advance(s);
        if (!in || in->channel != s->channel || in->len < 2 || in->len > 29)
            return 0;
        uint8_t hdr = in->pdu[0], n = in->len - 2, id = hdr & 3;
        const uint8_t *data = in->pdu + 2;
        uint32_t start = now - 80 - 8*n;
        if (start - s->next > s->window || in->pdu[1] != n || (hdr & 224) ||
            !((id == 1 && !n) || (id == 2 && valid(data, n)) ||
              (id == 3 && n == 2 && data[0] == 2))) return 0;
        s->synced = 1;
        s->window = 0;
        s->next = start;
        s->deadline = now + s->timeout;
        if (s->pending && ((hdr >> 2) & 1) != s->sn) {
            if (s->pending == 2) s->tx_len = 0;
            s->pending = 0;
            s->sn ^= 1;
        }
        int terminate = 0;
        if (((hdr >> 3) & 1) == s->nesn && (id != 2 || !s->rx_len)) {
            if (id == 2) {
                copy(s->rx, data, n);
                s->rx_len = n;
            }
            terminate = id == 3;
            s->nesn ^= 1;
        }
        /* Preserve an unacknowledged SN, but never start data on termination. */
        if (!s->pending) s->pending = s->tx_len && !terminate ? 2 : 1;
        out->at = now + 150;
        out->channel = s->channel;
        out->pdu[0] = s->pending | (s->nesn << 2) | (s->sn << 3);
        out->pdu[1] = s->pending == 2 ? s->tx_len : 0;
        copy(out->pdu+2, s->tx, out->pdu[1]);
        advance(s);
        if (terminate) {
            out->aa = s->aa;
            out->crc = s->crc;
            out->len = 2 + out->pdu[1];
            ll_disconnect(s, now + 1000);
            return 1;
        }
    }
    out->aa = s->aa;
    out->crc = s->crc;
    out->len = 2 + out->pdu[1];
    return 1;
}
