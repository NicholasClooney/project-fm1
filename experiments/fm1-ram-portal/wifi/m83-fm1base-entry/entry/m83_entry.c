/* M83 prototype: see m83_entry.h. Not for shipping: no device run, handoff teardown is the platform's to supply. */
#include "m83_entry.h"

/* ---- SHA-256 (single shot over a contiguous buffer, no streaming state beyond the 8 words) ---- */
static const uint32_t k256[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

static uint32_t ror(uint32_t x, uint32_t n) { return x >> n | x << (32u - n); }

static void sha_block(uint32_t h[8], const uint8_t *b)
{
    uint32_t w[64], a, c, d, e, f, g, i, t1, t2, x, y, bb, hh;
    for (i = 0; i < 16; i++)
        w[i] = (uint32_t)b[4 * i] << 24 | (uint32_t)b[4 * i + 1] << 16 | (uint32_t)b[4 * i + 2] << 8 | b[4 * i + 3];
    for (; i < 64; i++) {
        x = w[i - 15];
        y = w[i - 2];
        w[i] = w[i - 16] + (ror(x, 7) ^ ror(x, 18) ^ x >> 3) + w[i - 7] + (ror(y, 17) ^ ror(y, 19) ^ y >> 10);
    }
    a = h[0]; bb = h[1]; c = h[2]; d = h[3]; e = h[4]; f = h[5]; g = h[6]; hh = h[7];
    for (i = 0; i < 64; i++) {
        t1 = hh + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & f) ^ (~e & g)) + k256[i] + w[i];
        t2 = (ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & bb) ^ (a & c) ^ (bb & c));
        hh = g; g = f; f = e; e = d + t1; d = c; c = bb; bb = a; a = t1 + t2;
    }
    h[0] += a; h[1] += bb; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
}

void m83_sha256(const uint8_t *p, uint32_t n, uint8_t out[32])
{
    uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    uint8_t t[128];
    uint32_t i, r = n & 63u, whole = n - r, tl = r < 56u ? 64u : 128u;
    for (i = 0; i < whole; i += 64)
        sha_block(h, p + i);
    for (i = 0; i < 128; i++)
        t[i] = i < r ? p[whole + i] : 0;
    t[r] = 0x80;
    for (i = 0; i < 4; i++) {                     /* the length in bits, big-endian (n < 512 MiB) */
        t[tl - 1 - i] = (uint8_t)((n << 3) >> (8 * i));
    }
    t[tl - 5] = (uint8_t)(n >> 29);
    sha_block(h, t);
    if (tl == 128u)
        sha_block(h, t + 64);
    for (i = 0; i < 32; i++)
        out[i] = (uint8_t)(h[i >> 2] >> (24 - 8 * (i & 3u)));
}

/* ---- the receiver ---- */
static struct {
    uint8_t state, why;
    uint16_t code, next;
    uint32_t total, until;
} e;

static uint32_t rd32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }
static uint32_t rd16(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8; }

void m83_arm(uint16_t code, uint32_t now_ms)
{
    e.state = M83_ARMED;
    e.why = M83_OK;
    e.code = code;
    e.next = 0;
    e.total = 0;
    e.until = now_ms + M83_ARM_MS;
}

int m83_state(void) { return e.state; }

void m83_tick(uint32_t now_ms)
{
    if ((e.state == M83_ARMED || e.state == M83_RECV) && (int32_t)(now_ms - e.until) > 0)
        e.state = M83_OFF;
}

static uint32_t ack(uint8_t *r, uint32_t why)
{
    r[0] = 'F'; r[1] = 'W'; r[2] = M83_T_ACK; r[3] = (uint8_t)why;
    r[4] = (uint8_t)e.next; r[5] = (uint8_t)(e.next >> 8); r[6] = e.state; r[7] = 0;
    return 8;
}

uint32_t m83_rx(const uint8_t *p, uint32_t n, uint32_t now_ms, uint8_t *reply)
{
    uint8_t *dst = (uint8_t *)(uintptr_t)M83_BASE;
    uint32_t i, off, len;
    if (n < 4 || p[0] != 'F' || p[1] != 'W')
        return 0;
    if (e.state != M83_ARMED && e.state != M83_RECV)
        return 0;                                  /* not listening: stay silent */
    if (p[2] == M83_T_BEGIN) {                      /* 'F' 'W' 1 0, code16, length32 */
        if (n < 10u || rd16(p + 4) != e.code)
            return ack(reply, M83_E_CODE);
        len = rd32(p + 6);
        if (len != m83_pin_len || len > M83_MAX)
            return ack(reply, M83_E_LEN);
        e.state = M83_RECV;
        e.total = len;
        e.next = 0;
        e.until = now_ms + M83_ARM_MS;
        return ack(reply, M83_OK);
    }
    if (p[2] != M83_T_DATA || e.state != M83_RECV)
        return 0;
    if (n < 6u || rd16(p + 4) != e.next)            /* 'F' 'W' 2 0, seq16, bytes: in order only, a repeat is re-ACKed */
        return ack(reply, M83_E_ORDER);
    off = (uint32_t)e.next * M83_CHUNK;
    len = n - 6u;
    if (off >= e.total || len > e.total - off || (len != M83_CHUNK && len != e.total - off))
        return ack(reply, M83_E_LEN);
    for (i = 0; i < len; i++)
        dst[off + i] = p[6 + i];
    e.next++;
    if (off + len == e.total) {
        uint8_t h[32];
        m83_sha256(dst, e.total, h);
        for (i = 0; i < 32 && h[i] == m83_pin_sha256[i]; i++) {}
        e.state = i == 32u ? M83_READY : M83_FAIL;
        return ack(reply, i == 32u ? M83_OK : M83_E_HASH);
    }
    return ack(reply, M83_OK);
}
