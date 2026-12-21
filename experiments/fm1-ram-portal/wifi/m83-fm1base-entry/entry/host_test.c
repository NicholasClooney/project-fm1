/* Host test of the M83 receiver core: a fake image, shuffled / dropped / repeated / corrupted datagrams. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t ram[0x50000];
#define M83_HOST_TEST 1
#include "m83_entry.h"
#include "m83_entry.c"

const uint32_t m83_pin_len = 94312u;
uint8_t m83_pin_sha256[32];
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); return 1; } } while (0)

static uint32_t begin(uint8_t *b, uint16_t code, uint32_t len)
{
    b[0] = 'F'; b[1] = 'W'; b[2] = 1; b[3] = 0; b[4] = (uint8_t)code; b[5] = code >> 8;
    b[6] = (uint8_t)len; b[7] = len >> 8; b[8] = len >> 16; b[9] = len >> 24;
    return 10;
}
static uint32_t data(uint8_t *b, const uint8_t *img, uint32_t total, uint32_t seq)
{
    uint32_t off = seq * M83_CHUNK, n = total - off < M83_CHUNK ? total - off : M83_CHUNK;
    b[0] = 'F'; b[1] = 'W'; b[2] = 2; b[3] = 0; b[4] = (uint8_t)seq; b[5] = seq >> 8;
    memcpy(b + 6, img + off, n);
    return 6 + n;
}

int main(void)
{
    static uint8_t img[94312], pk[600], rp[8];
    uint32_t i, n, rn, seq, chunks = (94312 + M83_CHUNK - 1) / M83_CHUNK, t = 1000;
    srand(83);
    for (i = 0; i < sizeof img; i++) img[i] = (uint8_t)rand();
    m83_sha256(img, sizeof img, m83_pin_sha256);
    /* known answers: "" and "abc" */
    { uint8_t h[32]; m83_sha256((const uint8_t *)"abc", 3, h);
      CHECK(h[0] == 0xba && h[1] == 0x78 && h[31] == 0xad); m83_sha256((const uint8_t *)"", 0, h); CHECK(h[0] == 0xe3 && h[31] == 0x55); }
    CHECK(m83_rx(pk, begin(pk, 7, 94312), t, rp) == 0);             /* not armed: silent */
    m83_arm(4242, t);
    n = begin(pk, 1111, 94312); rn = m83_rx(pk, n, t, rp); CHECK(rn == 8 && rp[3] == M83_E_CODE);   /* wrong code */
    n = begin(pk, 4242, 94000); rn = m83_rx(pk, n, t, rp); CHECK(rn == 8 && rp[3] == M83_E_LEN);    /* not the pinned length */
    n = begin(pk, 4242, 94312); rn = m83_rx(pk, n, t, rp); CHECK(rn == 8 && rp[3] == 0 && m83_state() == M83_RECV);
    /* a lossy, reordering sender: go-back to the receiver's next, 30% drop, 10% duplicate, 5% out of order */
    for (seq = 0; seq < chunks;) {
        uint32_t send = seq;
        if (rand() % 20 == 0 && seq + 2 < chunks) send = seq + 2;     /* out of order */
        if (rand() % 10 < 3) { t += 5; seq = seq; continue; }         /* dropped: the sender retries the same seq */
        n = data(pk, img, 94312, send); rn = m83_rx(pk, n, t += 1, rp);
        if (rn) { uint32_t next = rp[4] | rp[5] << 8; seq = next; }
        if (rand() % 10 == 0) { rn = m83_rx(pk, n, t, rp); CHECK(rn == 8); }  /* duplicate */
    }
    CHECK(m83_state() == M83_READY);
    CHECK(memcmp((void *)(uintptr_t)M83_BASE, img, sizeof img) == 0);
    /* a flipped byte must fail the hash */
    m83_arm(9, t); begin(pk, 9, 94312); m83_rx(pk, 10, t, rp);
    for (seq = 0; seq < chunks; seq++) { n = data(pk, img, 94312, seq); if (seq == 5) pk[100] ^= 1; rn = m83_rx(pk, n, t, rp); }
    CHECK(m83_state() == M83_FAIL && rp[3] == M83_E_HASH);
    /* the window closes */
    m83_arm(9, t); m83_tick(t + M83_ARM_MS + 1); CHECK(m83_state() == M83_OFF);
    printf("host test ok: %u chunks of %u B, image %u B\n", chunks, M83_CHUNK, 94312u);
    return 0;
}
